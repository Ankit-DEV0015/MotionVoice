# MotionVoice System Architecture

## Directory Layout

- `backend/app/main.py`: FastAPI application, CORS, rate-limiter, REST & WebSocket routers.
- `backend/app/models/`: SQLAlchemy async ORM models (`User`, `CommunicationProfile`, `CaregiverPermission`, `Gesture`, `GestureRecording`, `TrainingJob`, `ModelVersion`, `CommunicationEvent`, `RecognitionSettings`).
- `backend/app/computer_vision/`: MediaPipe `HandTracker`, `feature_extractor.py`, and `smoothing.py` (EMA + One Euro Filter).
- `backend/app/ml/`: `GestureDataset`, `GestureGRU`, `BaselineClassifier`, `trainer.py`, `inference.py`.
- `backend/app/recognition/`: `IntentEngine` state machine and `RecognitionSession` manager.
- `backend/app/workers/training_worker.py`: Async background training execution and checkpoint persistence.
- `frontend/src/`: React + TypeScript + Tailwind CSS application with accessible UI, `WebcamOverlay`, Web Speech Synthesis hook, and Recharts analytics.
