# MotionVoice Model Card

## Model Overview

MotionVoice trains **per-user personalized gesture classifiers** rather than a single global sign-language model. Two architectures are supported:

1. **Temporal GRU (`gru`):** A 2-layer PyTorch Gated Recurrent Unit (hidden dimension 128, dropout 0.2) with a LayerNorm linear projection and masked final-valid-step pooling.
2. **Classical Baseline (`random_forest`):** A Scikit-learn Random Forest (200 trees, balanced class weights) trained on aggregated temporal statistics (mean, std, min-max range) of frame features.

## Input Features (`TEMPORAL_FEATURE_DIM = 118`)

- **Normalized Hand Coordinates (63):** 21 MediaPipe landmarks translated to wrist origin and scaled by maximum wrist-to-landmark distance.
- **Finger Joint Angles (15):** MCP, PIP, DIP angles across all 5 fingers.
- **Relative Pairwise Distances (13):** Key thumb-to-tip, fingertip-to-tip, wrist-to-tip, and palm-width distances.
- **Finger Extension Ratios (5):** Tip-to-wrist vs. MCP-to-wrist ratios.
- **Hand Orientation (3):** Unit normal vector of the palm plane.
- **Landmark Velocity (15):** Frame-to-frame displacement of wrist and fingertips.
- **Global Wrist Trajectory (3):** Cumulative wrist displacement from sequence start (preserves directional dynamic gestures).

## Training & Splitting Methodology

- **Leak-free splitting:** Train/validation splits are performed strictly at the **independent recording level** (`build_training_dataset`), never at the frame level.
- **Augmentation (train split only):** Small coordinate Gaussian noise, random time-warping, and moderate scale jitter. Directional mirroring is intentionally omitted so left/right directional gestures remain distinct.
- **Class balancing:** Inverse-frequency class weights in `CrossEntropyLoss` and `class_weight="balanced"` in Random Forest.

## Intent Verification Engine

Raw classifier predictions pass through a state machine (`IDLE -> TRACKING -> CANDIDATE -> CONFIRMING -> CONFIRMED -> COOLDOWN`) requiring:
- Minimum confidence threshold (default `0.85`, configurable).
- Minimum probability margin between top-1 and top-2 classes (default `0.15`).
- Stability duration (default `500 ms`).
- Neutral-class rejection (`neutral`, `_neutral`, `no_gesture`).
- Cooldown & repeat suppression (default `2000 ms`) to prevent continuously held gestures from triggering repeated speech.

## Known Limitations

- Prototype software; not clinically validated on individuals with Parkinson's disease or other neurological conditions.
- Single-hand tracking is enabled by default (`max_num_hands=1`).
- Performance depends on webcam lighting, framing, and sufficient independent training recordings (20–30 per gesture + 10+ neutral samples recommended).
