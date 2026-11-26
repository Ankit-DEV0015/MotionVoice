"""Unit tests for landmark normalization, feature extraction, and resampling."""
import numpy as np

from app.computer_vision.feature_extractor import (
    FRAME_FEATURE_DIM,
    TEMPORAL_FEATURE_DIM,
    extract_frame_features,
    extract_temporal_features,
    normalize_landmarks,
)
from app.computer_vision.smoothing import ExponentialMovingAverage, OneEuroFilter


def _make_hand(offset_x: float = 0.0) -> list[dict]:
    return [
        {"x": 0.5 + offset_x + i * 0.01, "y": 0.5 + (i % 5) * 0.02, "z": -0.01 * i}
        for i in range(21)
    ]


def test_normalize_landmarks_wrist_origin_and_scale():
    lm = np.random.RandomState(0).randn(21, 3).astype(np.float32) + 5.0
    norm = normalize_landmarks(lm)
    assert np.allclose(norm[0], np.zeros(3), atol=1e-6)
    max_dist = np.max(np.linalg.norm(norm, axis=1))
    assert max_dist <= 1.0 + 1e-5


def test_extract_frame_features_shape():
    lm = np.random.RandomState(1).rand(21, 3).astype(np.float32)
    feats = extract_frame_features(lm)
    assert feats.shape == (FRAME_FEATURE_DIM,)
    assert not np.isnan(feats).any()


def test_temporal_resampling_and_missing_frames():
    seq = [
        {"landmarks": _make_hand(0.0)},
        {"landmarks": []},  # missing frame should be interpolated
        {"landmarks": _make_hand(0.05)},
        {"landmarks": _make_hand(0.10)},
    ]
    features, mask = extract_temporal_features(seq, target_frames=30)
    assert features.shape == (30, TEMPORAL_FEATURE_DIM)
    assert mask.shape == (30,)
    assert mask.all()
    assert not np.isnan(features).any()


def test_empty_sequence_returns_zeros_and_false_mask():
    features, mask = extract_temporal_features([], target_frames=30)
    assert features.shape == (30, TEMPORAL_FEATURE_DIM)
    assert not mask.any()


def test_smoothing_filters():
    ema = ExponentialMovingAverage(alpha=0.5)
    a = np.ones((21, 3), dtype=np.float32)
    b = np.zeros((21, 3), dtype=np.float32)
    assert np.allclose(ema.update(a), a)
    assert np.allclose(ema.update(b), 0.5 * a)

    euro = OneEuroFilter(freq=15.0)
    out = euro(np.ones(63, dtype=np.float32))
    assert out.shape == (63,)
