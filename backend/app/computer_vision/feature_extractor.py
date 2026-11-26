"""Feature engineering pipeline — shared between training and inference."""
from __future__ import annotations

import numpy as np
from typing import Dict, List, Optional, Tuple


# MediaPipe landmark connections for angle computation
FINGER_TIP_IDS = [4, 8, 12, 16, 20]
FINGER_MCP_IDS = [1, 5, 9, 13, 17]
FINGER_PIP_IDS = [2, 6, 10, 14, 18]
FINGER_DIP_IDS = [3, 7, 11, 15, 19]

WRIST_ID = 0

# Selected landmark pairs for relative distance features
DISTANCE_PAIRS = [
    (4, 8), (4, 12), (4, 16), (4, 20),   # thumb to fingertips
    (8, 12), (8, 16), (8, 20),             # index to other tips
    (0, 4), (0, 8), (0, 12), (0, 16), (0, 20),  # wrist to tips
    (5, 17),                                # palm width
]


def parse_landmarks(frame_data: dict) -> Optional[np.ndarray]:
    """
    Extract a (21, 3) array from frame landmark data.
    Returns None if no hand detected.
    """
    landmarks = frame_data.get("landmarks")
    if not landmarks or len(landmarks) == 0:
        return None
    lms = landmarks[0] if isinstance(landmarks[0], list) else landmarks
    if len(lms) < 21:
        return None
    arr = np.array([[lm.get("x", 0), lm.get("y", 0), lm.get("z", 0)] for lm in lms[:21]], dtype=np.float32)
    return arr


def normalize_landmarks(landmarks: np.ndarray) -> np.ndarray:
    """
    Normalize landmarks to be wrist-relative and scale-invariant.
    Returns (21, 3) array.
    """
    # Wrist relative
    wrist = landmarks[WRIST_ID].copy()
    normalized = landmarks - wrist

    # Scale normalization: divide by max distance from wrist
    distances = np.linalg.norm(normalized, axis=1)
    max_dist = np.max(distances)
    if max_dist > 1e-6:
        normalized = normalized / max_dist

    return normalized


def compute_finger_angles(landmarks: np.ndarray) -> np.ndarray:
    """
    Compute joint angles for each finger (3 joints × 5 fingers = 15 angles).
    """
    angles = []
    for i in range(5):
        mcp = FINGER_MCP_IDS[i]
        pip = FINGER_PIP_IDS[i]
        dip = FINGER_DIP_IDS[i]
        tip = FINGER_TIP_IDS[i]
        base = WRIST_ID

        # MCP angle
        v1 = landmarks[base] - landmarks[mcp]
        v2 = landmarks[pip] - landmarks[mcp]
        angles.append(_angle_between(v1, v2))

        # PIP angle
        v1 = landmarks[mcp] - landmarks[pip]
        v2 = landmarks[dip] - landmarks[pip]
        angles.append(_angle_between(v1, v2))

        # DIP angle
        v1 = landmarks[pip] - landmarks[dip]
        v2 = landmarks[tip] - landmarks[dip]
        angles.append(_angle_between(v1, v2))

    return np.array(angles, dtype=np.float32)


def _angle_between(v1: np.ndarray, v2: np.ndarray) -> float:
    n1 = np.linalg.norm(v1)
    n2 = np.linalg.norm(v2)
    if n1 < 1e-6 or n2 < 1e-6:
        return 0.0
    cos_angle = np.dot(v1, v2) / (n1 * n2)
    cos_angle = np.clip(cos_angle, -1.0, 1.0)
    return float(np.arccos(cos_angle))


def compute_relative_distances(landmarks: np.ndarray) -> np.ndarray:
    """Relative distances between selected landmark pairs."""
    distances = []
    for (i, j) in DISTANCE_PAIRS:
        dist = np.linalg.norm(landmarks[i] - landmarks[j])
        distances.append(float(dist))
    return np.array(distances, dtype=np.float32)


def compute_finger_extensions(landmarks: np.ndarray) -> np.ndarray:
    """
    Extension ratio for each finger: 0=fully curled, 1=fully extended.
    """
    extensions = []
    for i in range(5):
        tip = landmarks[FINGER_TIP_IDS[i]]
        mcp = landmarks[FINGER_MCP_IDS[i]]
        wrist = landmarks[WRIST_ID]

        # Distance from tip to wrist vs mcp to wrist
        tip_dist = np.linalg.norm(tip - wrist)
        mcp_dist = np.linalg.norm(mcp - wrist)
        ratio = tip_dist / (mcp_dist + 1e-6)
        extensions.append(float(ratio))

    return np.array(extensions, dtype=np.float32)


def compute_hand_orientation(landmarks: np.ndarray) -> np.ndarray:
    """
    Compute hand orientation vector (normal to palm plane).
    Returns 3D unit vector.
    """
    # Palm vectors: wrist->index_mcp and wrist->pinky_mcp
    v1 = landmarks[5] - landmarks[0]   # wrist to index MCP
    v2 = landmarks[17] - landmarks[0]  # wrist to pinky MCP
    normal = np.cross(v1[:3], v2[:3])
    norm = np.linalg.norm(normal)
    if norm > 1e-6:
        normal = normal / norm
    return normal.astype(np.float32)


def extract_frame_features(landmarks: np.ndarray) -> np.ndarray:
    """
    Extract all static features from a single frame.
    Returns a 1D feature vector.
    """
    # Normalized landmark coordinates (21 × 3 = 63)
    norm_lm = normalize_landmarks(landmarks).flatten()

    # Finger angles (15)
    angles = compute_finger_angles(normalize_landmarks(landmarks))

    # Relative distances (len(DISTANCE_PAIRS))
    distances = compute_relative_distances(normalize_landmarks(landmarks))

    # Finger extensions (5)
    extensions = compute_finger_extensions(normalize_landmarks(landmarks))

    # Hand orientation (3)
    orientation = compute_hand_orientation(landmarks)

    return np.concatenate([norm_lm, angles, distances, extensions, orientation])


FRAME_FEATURE_DIM = 63 + 15 + len(DISTANCE_PAIRS) + 5 + 3  # 100


def compute_velocity(sequence: np.ndarray) -> np.ndarray:
    """
    Compute landmark velocity between consecutive frames.
    sequence: (T, 21, 3)
    Returns: (T, 21, 3) velocity, zeros at t=0
    """
    vel = np.zeros_like(sequence)
    vel[1:] = sequence[1:] - sequence[:-1]
    return vel


def compute_wrist_trajectory(sequence: np.ndarray) -> np.ndarray:
    """
    Global wrist trajectory (non-normalized).
    sequence: (T, 21, 3)
    Returns: (T, 3) cumulative displacement from start
    """
    wrist_positions = sequence[:, WRIST_ID, :]
    trajectory = wrist_positions - wrist_positions[0]
    return trajectory


def extract_temporal_features(
    sequence: List[dict],
    target_frames: int = 30,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Extract temporal feature sequence from a list of frame landmark dicts.
    Returns:
        features: (target_frames, feature_dim)
        mask: (target_frames,) bool — True where real data, False where padded
    """
    # Parse frames
    parsed: List[Optional[np.ndarray]] = [parse_landmarks(f) for f in sequence]

    # Interpolate missing frames
    landmarks_seq = _interpolate_missing(parsed)  # (T, 21, 3) or None for still-missing

    # Build feature matrix
    T = len(landmarks_seq)
    if T == 0:
        return np.zeros((target_frames, TEMPORAL_FEATURE_DIM), dtype=np.float32), np.zeros(target_frames, dtype=bool)

    # Compute velocity and wrist trajectory
    lm_array = np.stack([lm if lm is not None else np.zeros((21, 3)) for lm in landmarks_seq])
    velocity = compute_velocity(lm_array)  # (T, 21, 3)
    wrist_traj = compute_wrist_trajectory(lm_array)  # (T, 3)

    # Extract per-frame features
    frame_feats = []
    for t in range(T):
        if landmarks_seq[t] is None:
            frame_feats.append(np.zeros(FRAME_FEATURE_DIM, dtype=np.float32))
        else:
            frame_feats.append(extract_frame_features(landmarks_seq[t]))

    frame_feats_arr = np.stack(frame_feats)  # (T, FRAME_FEATURE_DIM)

    # Velocity summary (wrist + 4 fingertips): 5 × 3 = 15
    vel_summary = np.concatenate([
        velocity[:, WRIST_ID, :],
        velocity[:, 8, :],   # index tip
        velocity[:, 12, :],  # middle tip
        velocity[:, 16, :],  # ring tip
        velocity[:, 20, :],  # pinky tip
    ], axis=1)  # (T, 15)

    # Wrist trajectory (3)
    full_features = np.concatenate([frame_feats_arr, vel_summary, wrist_traj], axis=1)
    # shape: (T, FRAME_FEATURE_DIM + 15 + 3) = (T, 118)

    # Create validity mask
    is_valid = np.array([lm is not None for lm in landmarks_seq], dtype=bool)

    # Resample to target_frames
    resampled_features, resampled_mask = _resample_sequence(full_features, is_valid, target_frames)

    return resampled_features.astype(np.float32), resampled_mask


def _interpolate_missing(parsed: List[Optional[np.ndarray]]) -> List[Optional[np.ndarray]]:
    """Linear interpolation for missing frames with valid neighbors."""
    result = list(parsed)
    n = len(result)

    # Find valid indices
    valid_idx = [i for i, x in enumerate(result) if x is not None]
    if len(valid_idx) == 0:
        return result

    for i in range(n):
        if result[i] is None:
            # Find surrounding valid frames
            prev_valid = max((j for j in valid_idx if j < i), default=None)
            next_valid = min((j for j in valid_idx if j > i), default=None)
            if prev_valid is not None and next_valid is not None:
                alpha = (i - prev_valid) / (next_valid - prev_valid)
                result[i] = (1 - alpha) * result[prev_valid] + alpha * result[next_valid]

    return result


def _resample_sequence(
    features: np.ndarray,
    mask: np.ndarray,
    target_frames: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Resample/pad a variable-length feature sequence to target_frames.
    """
    T, D = features.shape
    out_features = np.zeros((target_frames, D), dtype=np.float32)
    out_mask = np.zeros(target_frames, dtype=bool)

    if T == 0:
        return out_features, out_mask

    if T == target_frames:
        out_features[:] = features
        out_mask[:] = mask
        return out_features, out_mask

    # Resample using linear interpolation along time axis
    src_indices = np.linspace(0, T - 1, target_frames)
    for d in range(D):
        out_features[:, d] = np.interp(src_indices, np.arange(T), features[:, d])

    # Mask: valid if interpolated from valid source frames
    mask_float = mask.astype(np.float32)
    interp_mask = np.interp(src_indices, np.arange(T), mask_float)
    out_mask[:] = interp_mask > 0.5

    return out_features, out_mask


def compute_temporal_statistics(sequence: List[dict]) -> np.ndarray:
    """
    Compute aggregated temporal statistics for classical ML baseline.
    Returns a 1D feature vector.
    """
    parsed = [parse_landmarks(f) for f in sequence if parse_landmarks(f) is not None]

    if len(parsed) == 0:
        feature_dim = FRAME_FEATURE_DIM + 20  # rough estimate
        return np.zeros(feature_dim, dtype=np.float32)

    frame_features = np.stack([extract_frame_features(lm) for lm in parsed])  # (T, D)

    # Statistical aggregates
    mean_features = frame_features.mean(axis=0)
    std_features = frame_features.std(axis=0)
    max_features = frame_features.max(axis=0)
    min_features = frame_features.min(axis=0)
    range_features = max_features - min_features

    return np.concatenate([mean_features, std_features, range_features]).astype(np.float32)


TEMPORAL_FEATURE_DIM = FRAME_FEATURE_DIM + 15 + 3  # 118
