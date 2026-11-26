# AGENTS.md — MotionVoice Coding Standards & Conventions

## Development Commands (Windows PowerShell)

### Backend
```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\backend
pytest -v
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend
```powershell
cd c:\Users\Ankit Kumar\Desktop\MotionVoice\frontend
npm run build
npm run dev
```

## Coding Standards
- **Backend (Python):**
  - Use `from __future__ import annotations`, type hints, and Pydantic v2 schemas (`app/schemas/__init__.py`).
  - Keep database access async via `AsyncSession` (`get_db` / `AsyncSessionLocal`).
  - Never persist raw webcam frames; only store extracted landmark sequences in `storage/datasets/`.
  - Keep preprocessing identical between `build_training_dataset` and `GRUInferenceEngine`.
- **Frontend (TypeScript / React):**
  - Strict TypeScript (`tsc && vite build` must pass with 0 errors).
  - All API calls go through `src/services/api.ts` with typed interfaces from `src/types/index.ts`.
  - Maintain accessible UI: visible focus indicators, large touch targets, `aria-label` / `aria-live`, high-contrast & reduced-motion support.
- **Engineering Rules:**
  - Never fabricate ML predictions, accuracy metrics, or placeholder API responses.
  - Never expose secrets or `.env` files.
  - Update `DEVELOPMENT_STATUS.md` after every major milestone.
