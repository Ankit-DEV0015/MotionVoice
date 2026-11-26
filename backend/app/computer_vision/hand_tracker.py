"""MediaPipe hand tracker — supports both MediaPipe Tasks HandLandmarker and legacy solutions."""
from __future__ import annotations

import base64
import time
from pathlib import Path
from typing import Dict

import cv2
import numpy as np

try:
    import mediapipe as mp
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False
    mp = None

DEFAULT_TASK_MODEL = Path(__file__).resolve().parent / "models" / "hand_landmarker.task"


class HandTracker:
    """
    Wraps MediaPipe Hand Landmarker for server-side hand landmark extraction.
    Create one instance per WebSocket session.
    """

    def __init__(
        self,
        max_num_hands: int = 1,
        min_detection_confidence: float = 0.5,
        min_tracking_confidence: float = 0.5,
        static_image_mode: bool = False,
        model_path: str | Path | None = None,
    ):
        self._available = MEDIAPIPE_AVAILABLE
        self._max_hands = max_num_hands
        self._mode = "none"
        self._hands = None
        self._landmarker = None

        if not self._available or mp is None:
            return

        # Prefer MediaPipe Tasks API (MediaPipe 0.10.20+ / 1.x)
        task_path = Path(model_path) if model_path else DEFAULT_TASK_MODEL
        if hasattr(mp, "tasks") and hasattr(mp.tasks, "vision") and task_path.exists():
            try:
                base_options = mp.tasks.BaseOptions(model_asset_path=str(task_path))
                options = mp.tasks.vision.HandLandmarkerOptions(
                    base_options=base_options,
                    running_mode=mp.tasks.vision.RunningMode.IMAGE,
                    num_hands=max_num_hands,
                    min_hand_detection_confidence=min_detection_confidence,
                    min_hand_presence_confidence=min_detection_confidence,
                    min_tracking_confidence=min_tracking_confidence,
                )
                self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
                self._mode = "tasks"
                return
            except Exception:
                self._landmarker = None

        # Fallback to legacy mp.solutions.hands if available
        if hasattr(mp, "solutions") and hasattr(mp.solutions, "hands"):
            self._mp_hands = mp.solutions.hands
            self._hands = self._mp_hands.Hands(
                static_image_mode=static_image_mode,
                max_num_hands=max_num_hands,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence,
            )
            self._mode = "solutions"

    def process_frame_bytes(self, frame_bytes: bytes) -> Dict:
        """Process a JPEG-encoded frame. Returns landmark dict for downstream use."""
        t0 = time.perf_counter()
        try:
            nparr = np.frombuffer(frame_bytes, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if frame is None:
                return self._empty_result("Invalid frame data", 0)
            return self._process_cv_frame(frame, t0)
        except Exception as e:
            return self._empty_result(f"Frame decode error: {e}", 0)

    def process_base64_frame(self, b64_data: str) -> Dict:
        """Process a base64-encoded JPEG frame."""
        t0 = time.perf_counter()
        try:
            if "," in b64_data:
                b64_data = b64_data.split(",", 1)[1]
            frame_bytes = base64.b64decode(b64_data)
            nparr = np.frombuffer(frame_bytes, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if frame is None:
                return self._empty_result("Invalid frame data", t0)
            return self._process_cv_frame(frame, t0)
        except Exception as e:
            return self._empty_result(f"Frame processing error: {e}", t0)

    def _process_cv_frame(self, frame: np.ndarray, t0: float) -> Dict:
        if not self._available or self._mode == "none":
            return self._empty_result("MediaPipe HandLandmarker not initialized", t0)

        h, w = frame.shape[:2]
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        all_landmarks = []
        all_handedness = []

        if self._mode == "tasks" and self._landmarker is not None:
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            results = self._landmarker.detect(mp_image)
            if results.hand_landmarks:
                for idx, hand_lms in enumerate(results.hand_landmarks):
                    lm_list = [
                        {
                            "x": float(lm.x),
                            "y": float(lm.y),
                            "z": float(lm.z),
                            "visibility": float(getattr(lm, "visibility", 1.0) or 1.0),
                        }
                        for lm in hand_lms
                    ]
                    all_landmarks.append(lm_list)
                    if results.handedness and idx < len(results.handedness) and results.handedness[idx]:
                        cat = results.handedness[idx][0]
                        all_handedness.append({
                            "label": getattr(cat, "category_name", "Unknown") or "Unknown",
                            "score": float(getattr(cat, "score", 0.0)),
                        })
                    else:
                        all_handedness.append({"label": "Unknown", "score": 0.0})

        elif self._mode == "solutions" and self._hands is not None:
            rgb_frame.flags.writeable = False
            results = self._hands.process(rgb_frame)
            rgb_frame.flags.writeable = True
            if results.multi_hand_landmarks:
                for idx, hand_lms in enumerate(results.multi_hand_landmarks):
                    lm_list = [
                        {
                            "x": float(lm.x),
                            "y": float(lm.y),
                            "z": float(lm.z),
                            "visibility": float(getattr(lm, "visibility", 1.0)),
                        }
                        for lm in hand_lms.landmark
                    ]
                    all_landmarks.append(lm_list)
                    if results.multi_handedness and idx < len(results.multi_handedness):
                        hand_info = results.multi_handedness[idx]
                        all_handedness.append({
                            "label": hand_info.classification[0].label,
                            "score": float(hand_info.classification[0].score),
                        })
                    else:
                        all_handedness.append({"label": "Unknown", "score": 0.0})

        inference_ms = int((time.perf_counter() - t0) * 1000)
        if not all_landmarks:
            return {
                "tracking_status": "no_hand",
                "landmarks": [],
                "handedness": [],
                "frame_width": w,
                "frame_height": h,
                "inference_ms": inference_ms,
            }

        return {
            "tracking_status": "tracking",
            "landmarks": all_landmarks,
            "handedness": all_handedness,
            "frame_width": w,
            "frame_height": h,
            "inference_ms": inference_ms,
        }

    def _empty_result(self, reason: str, t0: float) -> Dict:
        return {
            "tracking_status": "no_hand",
            "landmarks": [],
            "handedness": [],
            "frame_width": 0,
            "frame_height": 0,
            "inference_ms": int((time.perf_counter() - t0) * 1000) if t0 else 0,
            "error": reason,
        }

    def close(self):
        if self._hands is not None:
            self._hands.close()
        if self._landmarker is not None:
            self._landmarker.close()
