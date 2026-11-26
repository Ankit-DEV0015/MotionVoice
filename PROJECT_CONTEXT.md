# PROJECT_CONTEXT.md — MotionVoice

## Project Purpose
**MotionVoice — Personalized Gesture-to-Speech Communication Assistant** is an assistive communication prototype designed for individuals with speech difficulties and limited motor control (e.g., Parkinson's disease, stroke-related impairments, or neurological conditions). Instead of forcing users to learn standardized sign language or interact with keyboards, MotionVoice captures personalized hand movements via webcam, trains user-specific temporal machine learning models, verifies intentional activation, and converts recognized gestures into spoken phrases.

> **Disclaimer:** MotionVoice is an assistive communication prototype, not a clinically validated medical device or diagnostic tool. Spoken emergency phrases are local audio outputs only and do not automatically contact emergency services.

## Architecture & Technology Stack
- **Frontend (`frontend/`):** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router v6, Recharts, Axios, Native WebSocket, Browser `MediaDevices` API, Browser `SpeechSynthesis` API.
- **Backend (`backend/`):** Python 3.13 (compatible with 3.11+), FastAPI, Uvicorn, Pydantic v2, Async SQLAlchemy (`aiosqlite` / PostgreSQL), Alembic, WebSockets, Argon2 password hashing (`passlib[argon2]`), JWT (`python-jose`), SlowAPI rate limiting.
- **Computer Vision & ML (`backend/app/computer_vision/`, `backend/app/ml/`, `backend/app/recognition/`):**
  - OpenCV (`opencv-python-headless`) + MediaPipe Hand Landmarker (21 3D landmarks).
  - Shared feature engineering (`TEMPORAL_FEATURE_DIM = 118`): wrist-relative & scale-normalized coordinates, 15 finger joint angles, 13 relative distances, 5 finger extension ratios, 3D palm orientation, 15 fingertip/wrist velocities, 3D global wrist trajectory.
  - Temporal smoothing: Exponential Moving Average (EMA) and One Euro Filter (`smoothing.py`).
  - Classifiers: 2-layer PyTorch GRU (`GestureGRU`) and Scikit-learn Random Forest (`BaselineClassifier`).
  - Intent Verification Engine (`IntentEngine`): state machine `IDLE -> TRACKING -> CANDIDATE -> CONFIRMING -> CONFIRMED -> SPEAKING -> COOLDOWN -> IDLE` with confidence gating, probability margin, stability duration, neutral rejection, cooldown, and repeat suppression.
- **Infrastructure:** `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.github/workflows/ci.yml`.

## Key Engineering Decisions
1. **Privacy by default:** Raw webcam frames are processed in memory and never persisted to disk. Only extracted 21-point landmark sequences are stored in `storage/datasets/` when explicitly recorded for training.
2. **Leak-free evaluation:** `build_training_dataset` splits train/validation sets by independent recording (`GestureRecording`), never by frame.
3. **Editing phrase != retraining:** Updating a gesture's spoken phrase in `GestureLibraryPage` updates the DB mapping immediately without invalidating the trained classifier.
4. **Profile isolation:** `get_profile_with_access` and `_authenticate_ws` enforce strict owner and active-caregiver authorization across REST and WebSocket endpoints.
5. **Offline-capable quick communication:** Quick communication buttons in `LiveCommunicationPage` work via `SpeechSynthesis` even when no camera or trained model is available.
