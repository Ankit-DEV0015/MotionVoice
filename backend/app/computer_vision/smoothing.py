"""Temporal smoothing filters for landmark sequences."""
from __future__ import annotations

import numpy as np
from typing import Optional


class ExponentialMovingAverage:
    """EMA smoother for landmark positions."""

    def __init__(self, alpha: float = 0.7):
        """
        alpha close to 1.0 = fast response (less smoothing).
        alpha close to 0.0 = heavy smoothing (slow response).
        """
        self.alpha = alpha
        self._state: Optional[np.ndarray] = None

    def update(self, landmarks: Optional[np.ndarray]) -> Optional[np.ndarray]:
        if landmarks is None:
            return self._state
        if self._state is None:
            self._state = landmarks.copy()
        else:
            self._state = self.alpha * landmarks + (1 - self.alpha) * self._state
        return self._state.copy()

    def reset(self):
        self._state = None


class OneEuroFilter:
    """
    One Euro Filter for real-time landmark smoothing.
    Adapts cutoff frequency based on velocity.
    """

    def __init__(self, freq: float = 15.0, min_cutoff: float = 1.0, beta: float = 0.0, d_cutoff: float = 1.0):
        self.freq = freq
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev: Optional[np.ndarray] = None
        self._dx_prev: Optional[np.ndarray] = None

    def __call__(self, x: np.ndarray, timestamp: Optional[float] = None) -> np.ndarray:
        if self._x_prev is None:
            self._x_prev = x.copy()
            self._dx_prev = np.zeros_like(x)
            return x

        # Derivative estimate
        dx = (x - self._x_prev) * self.freq
        # Smooth derivative
        a_d = self._alpha(self.d_cutoff)
        dx_filtered = a_d * dx + (1 - a_d) * self._dx_prev

        # Adaptive cutoff
        cutoff = self.min_cutoff + self.beta * np.abs(dx_filtered)
        alpha = self._alpha_array(cutoff)
        x_filtered = alpha * x + (1 - alpha) * self._x_prev

        self._x_prev = x_filtered.copy()
        self._dx_prev = dx_filtered
        return x_filtered

    def _alpha(self, cutoff: float) -> float:
        te = 1.0 / self.freq
        tau = 1.0 / (2.0 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / te)

    def _alpha_array(self, cutoff: np.ndarray) -> np.ndarray:
        te = 1.0 / self.freq
        tau = 1.0 / (2.0 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / te)

    def reset(self):
        self._x_prev = None
        self._dx_prev = None


class LandmarkSmoother:
    """
    Applies smoothing to MediaPipe landmark arrays (21, 3).
    Supports EMA and One Euro Filter.
    """

    def __init__(self, method: str = "ema", alpha: float = 0.7, freq: float = 15.0, enabled: bool = True):
        self.enabled = enabled
        self.method = method
        if method == "ema":
            self._filter = ExponentialMovingAverage(alpha=alpha)
        else:
            self._filter = OneEuroFilter(freq=freq)

    def smooth(self, landmarks: Optional[np.ndarray]) -> Optional[np.ndarray]:
        if not self.enabled or landmarks is None:
            return landmarks
        if self.method == "ema":
            return self._filter.update(landmarks)
        else:
            flat = landmarks.flatten()
            smoothed = self._filter(flat)
            return smoothed.reshape(landmarks.shape)

    def reset(self):
        if hasattr(self._filter, "reset"):
            self._filter.reset()
