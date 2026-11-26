"""Real-time inference engine — loads active model and predicts gesture."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch

from app.ml.temporal_model import GestureGRU, load_model
from app.ml.baseline import BaselineClassifier
from app.computer_vision.feature_extractor import (
    extract_temporal_features,
    compute_temporal_statistics,
    TEMPORAL_FEATURE_DIM,
)


class GRUInferenceEngine:
    """
    Real-time inference wrapper for the GRU model.
    Maintains a sliding window of recent frames.
    """

    def __init__(
        self,
        checkpoint_path: str,
        preprocessing_config: dict,
        device_str: str = "cpu",
    ):
        self._model, self._class_mapping, self._prep_config = load_model(checkpoint_path)
        if preprocessing_config:
            self._prep_config.update(preprocessing_config)
        self._target_frames = self._prep_config.get("target_frames", 30)
        self._device = torch.device(device_str)
        self._model = self._model.to(self._device)
        self._model.eval()

        # Class index to name
        self._idx_to_class: Dict[int, str] = {
            int(k): v for k, v in self._class_mapping.items()
        }

    @property
    def class_names(self) -> List[str]:
        return list(self._idx_to_class.values())

    def predict(self, frame_sequence: List[dict]) -> dict:
        """
        Predict gesture from a list of frame landmark dicts.
        Returns prediction dict with confidence and all class probabilities.
        """
        t0 = time.perf_counter()

        features, mask = extract_temporal_features(frame_sequence, self._target_frames)
        features_tensor = torch.tensor(features, dtype=torch.float32).unsqueeze(0).to(self._device)
        mask_tensor = torch.tensor(mask, dtype=torch.bool).unsqueeze(0).to(self._device)

        self._model.eval()
        with torch.no_grad():
            probs = torch.softmax(self._model(features_tensor, mask_tensor), dim=-1)

        probs_np = probs.cpu().numpy()[0]  # (num_classes,)
        pred_idx = int(np.argmax(probs_np))
        confidence = float(probs_np[pred_idx])

        # Probability margin between top-1 and top-2
        sorted_probs = np.sort(probs_np)[::-1]
        margin = float(sorted_probs[0] - sorted_probs[1]) if len(sorted_probs) > 1 else 1.0

        inference_ms = int((time.perf_counter() - t0) * 1000)

        return {
            "predicted_class": self._idx_to_class.get(pred_idx, "unknown"),
            "predicted_idx": pred_idx,
            "confidence": confidence,
            "probability_margin": margin,
            "all_probabilities": {
                self._idx_to_class.get(i, str(i)): float(p)
                for i, p in enumerate(probs_np)
            },
            "inference_ms": inference_ms,
            "valid_frame_ratio": float(mask.sum() / max(1, len(mask))),
        }


class BaselineInferenceEngine:
    """Inference wrapper for the RF baseline."""

    def __init__(self, checkpoint_path: str):
        self._clf = BaselineClassifier.load(checkpoint_path)

    def predict(self, frame_sequence: List[dict]) -> dict:
        t0 = time.perf_counter()
        features = compute_temporal_statistics(frame_sequence)
        probs_arr = self._clf.predict_proba(features.reshape(1, -1))[0]
        pred_idx = int(np.argmax(probs_arr))
        confidence = float(probs_arr[pred_idx])
        sorted_probs = np.sort(probs_arr)[::-1]
        margin = float(sorted_probs[0] - sorted_probs[1]) if len(sorted_probs) > 1 else 1.0
        inference_ms = int((time.perf_counter() - t0) * 1000)

        return {
            "predicted_class": self._clf.class_mapping.get(pred_idx, "unknown"),
            "predicted_idx": pred_idx,
            "confidence": confidence,
            "probability_margin": margin,
            "inference_ms": inference_ms,
        }


def create_inference_engine(
    architecture: str,
    checkpoint_path: str,
    preprocessing_config: dict,
) -> GRUInferenceEngine | BaselineInferenceEngine:
    if architecture == "gru":
        return GRUInferenceEngine(checkpoint_path, preprocessing_config)
    elif architecture == "random_forest":
        return BaselineInferenceEngine(checkpoint_path)
    else:
        raise ValueError(f"Unknown architecture: {architecture}")
