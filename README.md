# MotionVoice — Personalized Gesture-to-Speech Communication Assistant

**Your movements. Your voice.**

MotionVoice is an assistive communication prototype designed for individuals with speech difficulties and limited motor control (such as Parkinson's disease, stroke-related impairments, or neurological conditions). Instead of requiring standardized sign language or precise keyboard/touchscreen input, MotionVoice learns **user-specific** static and dynamic hand gestures via a standard webcam, verifies intentional activation, and converts recognized gestures into spoken phrases.

> **Disclaimer:** MotionVoice is an assistive communication prototype, not a clinically validated medical device or diagnostic tool. Spoken emergency phrases are local audio outputs only and do not automatically contact emergency services.

---

## Architecture

```mermaid
flowchart LR
    Cam["Browser Webcam (MediaDevices)"] -->|"JPEG Frames (~12 FPS) via WSS/WS"| WS["FastAPI WebSocket (/ws/v1/recognition)"]
    WS --> MP["MediaPipe Hand Landmarker (21 3D Landmarks)"]
    MP --> FE["Feature Engineering (Wrist-Relative, Scale-Norm, Angles, Velocity)"]
    FE --> ML["Personalized Classifier (PyTorch GRU / RF Baseline)"]
    ML --> IE["Intent Verification Engine (Confidence, Margin, Stability, Cooldown)"]
    IE -->|"Confirmed Phrase"| TTS["Browser Web Speech Synthesis API"]
    IE -->|"Logged Event"| DB[("SQLite / PostgreSQL")]
```

### Recognition Sequence

```mermaid
sequenceDiagram
    participant U as User
    participant FE as React Frontend
    participant WS as FastAPI WebSocket
    participant ML as GRU + Intent Engine
    participant TTS as Web Speech API

    U->>FE: Performs personalized gesture
    FE->>WS: Streams compressed frame (backpressure-guarded)
    WS->>ML: Extracts 21 landmarks & temporal features
    ML->>ML: IDLE -> TRACKING -> CANDIDATE -> CONFIRMING -> CONFIRMED
    ML-->>FE: Sends landmarks + recognition state + confirmed phrase
    FE->>FE: Renders live hand skeleton overlay
    FE->>TTS: Speaks confirmed phrase (unless muted/manual mode)
    ML->>ML: Enters COOLDOWN to prevent repeated speech
```

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router, Recharts, Axios, Native WebSocket, MediaDevices API, Web Speech Synthesis API.
- **Backend:** Python, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy (async), Alembic, WebSockets, Argon2 password hashing, SlowAPI rate limiting.
- **Computer Vision & ML:** OpenCV, MediaPipe Hand Landmarker, PyTorch (2-layer GRU), Scikit-learn (Random Forest baseline), NumPy, Pandas, Joblib.
- **Infrastructure:** Docker, Docker Compose, GitHub Actions CI, Pytest.

---

## Windows PowerShell Setup

### 1. Backend Terminal

```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\backend
Copy-Item .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API documentation will be available at `http://localhost:8000/docs`.

### 2. Frontend Terminal

```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173` in a modern browser (Chrome or Edge recommended for Web Speech Synthesis and MediaDevices).

---

## Gesture Recording & Model Training Workflow

1. **Create a Profile & Gesture:** Register as a Patient or Caregiver, open **Train Gestures**, and define at least 2–3 custom gestures (e.g., *Water*, *Help*, *Yes*) with their spoken phrases.
2. **Record Independent Samples:** Turn on the webcam and record 20–30 independent performances per gesture across natural variations (distance, speed, hand position).
3. **Record Neutral Movements:** Enable **Record Neutral / Resting Movements** and capture 10+ samples of resting hands and ordinary repositioning so the model learns to reject unintended motion.
4. **Validate Dataset Quality:** Review tracking quality, sample counts, and warnings in Step 3.
5. **Train Personalized Model:** Choose **Temporal PyTorch GRU** (or **Random Forest Baseline**) and start the background training job.
6. **Activate & Communicate:** Activate the trained model version, open **Live Communication**, and perform your gestures.

---

## Running Tests

```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\backend
pytest -v
```

```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\frontend
npm run build
```

---

## Privacy & Security

- Raw camera frames are processed in memory and **never persisted to disk** by default.
- Only extracted 21-point landmark sequences are stored locally for training when recorded by the user.
- Passwords are hashed with Argon2; API and WebSocket endpoints enforce JWT authentication and profile-level authorization between patients and caregivers.
