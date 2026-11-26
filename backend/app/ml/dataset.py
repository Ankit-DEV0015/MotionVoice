"""Dataset loader for training the GRU and baseline models."""
from __future__ import annotations

import os
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader


class GestureDataset(Dataset):
    """
    PyTorch Dataset for temporal gesture sequences.
    Each sample is (features, mask, label_index).
    """

    def __init__(
        self,
        samples: List[Tuple[np.ndarray, np.ndarray, int]],  # (features, mask, label)
        augment: bool = False,
    ):
        self.samples = samples
        self.augment = augment

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        features, mask, label = self.samples[idx]
        features = features.copy().astype(np.float32)

        if self.augment:
            features = _augment_sequence(features, mask)

        return (
            torch.tensor(features, dtype=torch.float32),
            torch.tensor(mask, dtype=torch.bool),
            torch.tensor(label, dtype=torch.long),
        )


def _augment_sequence(features: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Apply data augmentation to a feature sequence."""
    aug = features.copy()
    T, D = aug.shape

    # Small coordinate noise (affects landmark coordinates, not angles/distances)
    if random.random() < 0.5:
        noise = np.random.normal(0, 0.01, aug.shape).astype(np.float32)
        aug += noise

    # Time warping (randomly stretch/compress sections)
    if random.random() < 0.4:
        aug = _time_warp(aug, sigma=0.2)

    # Scale variation on landmark-related features (first 63 dims)
    if random.random() < 0.3:
        scale = np.random.uniform(0.9, 1.1)
        aug[:, :63] *= scale

    return aug


def _time_warp(features: np.ndarray, sigma: float = 0.2) -> np.ndarray:
    """Apply random time warping to a sequence."""
    T, D = features.shape
    # Create smooth random time distortion
    num_knots = max(2, T // 5)
    knot_positions = np.linspace(0, T - 1, num_knots)
    knot_values = knot_positions + np.random.normal(0, sigma * T / num_knots, num_knots)
    knot_values = np.clip(knot_values, 0, T - 1)
    knot_values[0] = 0
    knot_values[-1] = T - 1

    # Interpolate warp
    warped_time = np.interp(np.arange(T), knot_positions, knot_values)
    warped_features = np.zeros_like(features)
    for d in range(D):
        warped_features[:, d] = np.interp(np.arange(T), warped_time, features[:, d])
    return warped_features


def load_recording_data(landmark_file_path: str) -> Optional[dict]:
    """Load a recording's landmark sequence from disk."""
    try:
        data = np.load(landmark_file_path, allow_pickle=True).item()
        return data
    except Exception:
        return None


def build_training_dataset(
    recordings_by_gesture: Dict[str, List[str]],  # gesture_name -> [file_paths]
    target_frames: int = 30,
    test_split: float = 0.2,
    seed: int = 42,
) -> Tuple[GestureDataset, GestureDataset, Dict[int, str], Dict[str, int], List[str]]:
    """
    Build training and validation datasets from recordings.
    Splits by recording (not by frame) to avoid data leakage.

    Returns: (train_dataset, val_dataset, idx_to_class, class_to_idx, warnings)
    """
    from app.computer_vision.feature_extractor import extract_temporal_features

    rng = random.Random(seed)
    all_samples: List[Tuple[np.ndarray, np.ndarray, int]] = []
    warnings = []

    # Create class mapping
    gesture_names = sorted(recordings_by_gesture.keys())
    class_to_idx = {name: idx for idx, name in enumerate(gesture_names)}
    idx_to_class = {idx: name for name, idx in class_to_idx.items()}

    for gesture_name, file_paths in recordings_by_gesture.items():
        label_idx = class_to_idx[gesture_name]
        valid_count = 0

        for fp in file_paths:
            data = load_recording_data(fp)
            if data is None:
                warnings.append(f"Could not load recording: {fp}")
                continue

            landmark_sequence = data.get("landmark_sequence", [])
            if len(landmark_sequence) == 0:
                warnings.append(f"Empty landmark sequence in: {fp}")
                continue

            features, mask = extract_temporal_features(landmark_sequence, target_frames)
            valid_ratio = mask.sum() / max(1, len(mask))
            if valid_ratio < 0.3:
                warnings.append(f"Low tracking quality ({valid_ratio:.1%}) in {fp}")
                continue

            all_samples.append((features, mask, label_idx))
            valid_count += 1

        if valid_count < 5:
            warnings.append(f"Gesture '{gesture_name}' has only {valid_count} valid recordings")

    if len(all_samples) == 0:
        raise ValueError("No valid training samples found")

    # Split by sample (each sample is one independent recording)
    rng.shuffle(all_samples)
    split_idx = max(1, int(len(all_samples) * (1 - test_split)))
    train_samples = all_samples[:split_idx]
    val_samples = all_samples[split_idx:]

    # Ensure at least one sample in each split
    if len(val_samples) == 0:
        val_samples = train_samples[-1:]
        train_samples = train_samples[:-1]

    return (
        GestureDataset(train_samples, augment=True),
        GestureDataset(val_samples, augment=False),
        idx_to_class,
        class_to_idx,
        warnings,
    )
