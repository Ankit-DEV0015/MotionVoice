"""WebSocket recognition session manager."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections import deque
from typing import Deque, Dict, List, Optional

from app.computer_vision.hand_tracker import HandTracker
from app.computer_vision.smoothing import LandmarkSmoother
from app.ml.inference import create_inference_engine
from app.recognition.intent_engine import IntentEngine, IntentConfig, RecognitionState
from app.config import get_settings

settings = get_settings()


class RecognitionSession:
    """
    Manages the full pipeline for one WebSocket connection:
    frame processing → landmark extraction → smoothing → inference → intent checking.
    """

    def __init__(
        self,
        profile_id: str,
        gesture_to_phrase: Dict[str, str],
        recognition_config: dict,
        model_checkpoint: Optional[str] = None,
        model_architecture: Optional[str] = None,
        preprocessing_config: Optional[dict] = None,
    ):
        self.profile_id = profile_id
        self.session_id = str(uuid.uuid4())
        self._hand_tracker = HandTracker(max_num_hands=1)
        self._smoother = LandmarkSmoother(
            enabled=recognition_config.get("smoothing_enabled", True),
            alpha=recognition_config.get("smoothing_alpha", 0.7),
        )
        self._intent_config = IntentConfig(
            confidence_threshold=recognition_config.get("confidence_threshold", 0.85),
            probability_margin=recognition_config.get("probability_margin", 0.15),
            stability_duration_ms=recognition_config.get("stability_duration_ms", 500),
            cooldown_ms=recognition_config.get("cooldown_ms", 2000),
        )
        self._intent_engine = IntentEngine(self._intent_config, gesture_to_phrase)

        # Sliding window of recent frames for inference
        self._window_size = settings.ws_capture_fps * 2  # ~2 seconds
        self._frame_window: Deque[dict] = deque(maxlen=self._window_size)

        # Inference engine
        self._inference_engine = None
        if model_checkpoint and model_architecture:
            try:
                self._inference_engine = create_inference_engine(
                    model_architecture,
                    model_checkpoint,
                    preprocessing_config or {},
                )
            except Exception as e:
                print(f"[RecognitionSession] Failed to load model: {e}")

        self._frame_count = 0
        self._last_inference_time = 0.0
        self._inference_interval = 0.2  # run inference every ~200ms

    async def process_frame(self, frame_data: str) -> dict:
        """
        Process a base64 frame. Returns a result dict ready to send to frontend.
        """
        t0 = time.perf_counter()
        frame_id = str(self._frame_count)
        self._frame_count += 1
        timestamp = time.time()

        # Extract landmarks
        tracking_result = self._hand_tracker.process_base64_frame(frame_data)
        tracking_status = tracking_result.get("tracking_status", "no_hand")
        landmarks = tracking_result.get("landmarks", [])
        handedness = tracking_result.get("handedness", [])
        inference_ms = tracking_result.get("inference_ms", 0)

        # Build frame dict for feature extraction
        frame_dict = {
            "landmarks": landmarks[0] if landmarks else [],
            "timestamp": timestamp,
        }
        self._frame_window.append(frame_dict)

        # Normalize landmarks for overlay rendering
        normalized_landmarks = None
        if landmarks:
            w = tracking_result.get("frame_width", 1) or 1
            h = tracking_result.get("frame_height", 1) or 1
            normalized_landmarks = [
                {"x": lm["x"], "y": lm["y"], "z": lm["z"]}
                for lm in landmarks[0]
            ]

        # Run inference if engine available and interval elapsed
        prediction = None
        now = time.perf_counter()
        if (
            self._inference_engine is not None
            and tracking_status == "tracking"
            and (now - self._last_inference_time) >= self._inference_interval
            and len(self._frame_window) >= 10
        ):
            try:
                prediction = self._inference_engine.predict(list(self._frame_window))
                self._last_inference_time = now
            except Exception as e:
                prediction = None

        # Run intent engine
        intent_result = self._intent_engine.update(tracking_status, prediction, time.monotonic())

        total_ms = int((time.perf_counter() - t0) * 1000)

        return {
            "type": "recognition",
            "frame_id": frame_id,
            "timestamp": timestamp,
            "tracking_status": tracking_status,
            "hand_landmarks": normalized_landmarks,
            "predicted_gesture": intent_result.get("predicted_gesture"),
            "predicted_gesture_id": None,
            "confidence": intent_result.get("confidence"),
            "probability_margin": intent_result.get("probability_margin"),
            "recognition_state": intent_result.get("recognition_state", "IDLE"),
            "confirmed_phrase": intent_result.get("confirmed_phrase"),
            "event_id": intent_result.get("event_id"),
            "model_version": "active",
            "inference_latency_ms": intent_result.get("inference_ms") or total_ms,
            "rejection_reason": intent_result.get("rejection_reason"),
        }

    def update_gesture_map(self, gesture_to_phrase: Dict[str, str]):
        self._intent_engine.update_gesture_map(gesture_to_phrase)

    def update_config(self, config: dict):
        new_intent_config = IntentConfig(**{
            k: v for k, v in config.items()
            if k in IntentConfig.__dataclass_fields__
        })
        self._intent_engine.update_config(new_intent_config)

    def close(self):
        self._hand_tracker.close()
