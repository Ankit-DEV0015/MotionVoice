"""Intent recognition state machine and engine."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Callable, Dict, List, Optional


class RecognitionState(str, Enum):
    IDLE = "IDLE"
    TRACKING = "TRACKING"
    CANDIDATE = "CANDIDATE"
    CONFIRMING = "CONFIRMING"
    CONFIRMED = "CONFIRMED"
    SPEAKING = "SPEAKING"
    COOLDOWN = "COOLDOWN"


@dataclass
class IntentConfig:
    confidence_threshold: float = 0.85
    probability_margin: float = 0.15
    stability_duration_ms: int = 500
    cooldown_ms: int = 2000
    min_valid_frame_ratio: float = 0.5
    repeat_suppression: bool = True


@dataclass
class PredictionWindow:
    gesture: str
    confidence: float
    margin: float
    timestamp: float
    inference_ms: int
    all_probs: Dict[str, float] = field(default_factory=dict)


class IntentEngine:
    """
    State machine that converts per-window predictions into confirmed speech events.

    States:
        IDLE -> TRACKING: hand detected
        TRACKING -> CANDIDATE: confidence >= threshold
        CANDIDATE -> CONFIRMING: same gesture predicted for stability_duration
        CANDIDATE -> TRACKING: different gesture predicted
        CONFIRMING -> CONFIRMED: stability maintained
        CONFIRMING -> TRACKING: confidence drops
        CONFIRMED -> SPEAKING: phrase output
        SPEAKING -> COOLDOWN: speech queued
        COOLDOWN -> IDLE: cooldown expired
        Any -> IDLE: hand lost
    """

    def __init__(self, config: IntentConfig, gesture_to_phrase: Dict[str, str]):
        self.config = config
        self.gesture_to_phrase = gesture_to_phrase
        self._state = RecognitionState.IDLE
        self._candidate_gesture: Optional[str] = None
        self._candidate_start_time: Optional[float] = None
        self._last_confirmed_gesture: Optional[str] = None
        self._cooldown_start: Optional[float] = None
        self._last_prediction: Optional[PredictionWindow] = None
        self._on_confirmed_callbacks: List[Callable] = []
        self._rejection_reason: Optional[str] = None

    @property
    def state(self) -> RecognitionState:
        return self._state

    def add_confirmed_callback(self, callback: Callable):
        self._on_confirmed_callbacks.append(callback)

    def reset(self):
        self._state = RecognitionState.IDLE
        self._candidate_gesture = None
        self._candidate_start_time = None
        self._last_confirmed_gesture = None
        self._cooldown_start = None
        self._rejection_reason = None

    def update(
        self,
        tracking_status: str,
        prediction: Optional[dict],
        timestamp: Optional[float] = None,
    ) -> dict:
        """
        Feed a new frame prediction into the state machine.
        Returns the current state result dict.
        """
        now = timestamp or time.monotonic()
        self._rejection_reason = None

        # Handle cooldown
        if self._state == RecognitionState.COOLDOWN:
            elapsed = (now - self._cooldown_start) * 1000 if self._cooldown_start else 0
            if elapsed >= self.config.cooldown_ms:
                self._state = RecognitionState.IDLE
                self._last_confirmed_gesture = None
            return self._result(now, prediction)

        # Handle no hand
        if tracking_status in ("no_hand", "lost"):
            if self._state not in (RecognitionState.IDLE,):
                self._state = RecognitionState.IDLE
                self._candidate_gesture = None
                self._candidate_start_time = None
                self._rejection_reason = "hand_lost"
            return self._result(now, prediction)

        # Hand present
        if self._state == RecognitionState.IDLE:
            self._state = RecognitionState.TRACKING

        if prediction is None or prediction.get("valid_frame_ratio", 1.0) < self.config.min_valid_frame_ratio:
            self._state = RecognitionState.TRACKING
            self._rejection_reason = "insufficient_tracking"
            return self._result(now, prediction)

        confidence = prediction.get("confidence", 0.0)
        margin = prediction.get("probability_margin", 0.0)
        gesture = prediction.get("predicted_class", "")

        # Update last prediction
        self._last_prediction = PredictionWindow(
            gesture=gesture,
            confidence=confidence,
            margin=margin,
            timestamp=now,
            inference_ms=prediction.get("inference_ms", 0),
            all_probs=prediction.get("all_probabilities", {}),
        )

        # Confidence gate
        if confidence < self.config.confidence_threshold:
            self._state = RecognitionState.TRACKING
            self._candidate_gesture = None
            self._candidate_start_time = None
            self._rejection_reason = f"low_confidence ({confidence:.2f} < {self.config.confidence_threshold:.2f})"
            return self._result(now, prediction)

        # Margin gate
        if margin < self.config.probability_margin:
            self._state = RecognitionState.TRACKING
            self._candidate_gesture = None
            self._candidate_start_time = None
            self._rejection_reason = f"low_margin ({margin:.2f} < {self.config.probability_margin:.2f})"
            return self._result(now, prediction)

        # Neutral class
        if gesture in ("neutral", "_neutral", "no_gesture"):
            self._state = RecognitionState.TRACKING
            self._candidate_gesture = None
            self._candidate_start_time = None
            self._rejection_reason = "neutral_gesture"
            return self._result(now, prediction)

        # We have a qualifying prediction
        if self._state == RecognitionState.TRACKING:
            self._state = RecognitionState.CANDIDATE
            self._candidate_gesture = gesture
            self._candidate_start_time = now

        elif self._state in (RecognitionState.CANDIDATE, RecognitionState.CONFIRMING):
            if gesture != self._candidate_gesture:
                # Different gesture — restart
                self._state = RecognitionState.CANDIDATE
                self._candidate_gesture = gesture
                self._candidate_start_time = now
                self._rejection_reason = "gesture_changed"
            else:
                # Same gesture — check stability duration
                elapsed_ms = (now - self._candidate_start_time) * 1000
                if elapsed_ms >= self.config.stability_duration_ms:
                    # Suppress repeat
                    if self.config.repeat_suppression and gesture == self._last_confirmed_gesture:
                        self._state = RecognitionState.COOLDOWN
                        self._cooldown_start = now
                        self._rejection_reason = "repeat_suppressed"
                        return self._result(now, prediction)

                    # CONFIRMED!
                    self._state = RecognitionState.CONFIRMED
                    confirmed_phrase = self.gesture_to_phrase.get(gesture, gesture)
                    event_id = str(uuid.uuid4())
                    self._last_confirmed_gesture = gesture

                    # Fire callbacks
                    for cb in self._on_confirmed_callbacks:
                        try:
                            cb(gesture, confirmed_phrase, confidence, event_id)
                        except Exception:
                            pass

                    # Transition to cooldown
                    self._state = RecognitionState.COOLDOWN
                    self._cooldown_start = now

                    return self._result(now, prediction, confirmed_phrase=confirmed_phrase, event_id=event_id)
                else:
                    self._state = RecognitionState.CONFIRMING

        return self._result(now, prediction)

    def _result(self, now: float, prediction: Optional[dict], confirmed_phrase: Optional[str] = None, event_id: Optional[str] = None) -> dict:
        result = {
            "recognition_state": self._state.value,
            "candidate_gesture": self._candidate_gesture,
            "rejection_reason": self._rejection_reason,
            "confirmed_phrase": confirmed_phrase,
            "event_id": event_id,
        }
        if prediction:
            result.update({
                "predicted_gesture": prediction.get("predicted_class"),
                "confidence": prediction.get("confidence"),
                "probability_margin": prediction.get("probability_margin"),
                "inference_ms": prediction.get("inference_ms"),
            })
        return result

    def update_gesture_map(self, gesture_to_phrase: Dict[str, str]):
        self.gesture_to_phrase = gesture_to_phrase

    def update_config(self, config: IntentConfig):
        self.config = config
