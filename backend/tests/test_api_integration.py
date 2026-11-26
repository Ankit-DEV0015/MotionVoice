"""Integration tests for Auth, Profiles, Gestures, Recordings, and Communications API."""
import os
import tempfile
import pytest
from httpx import ASGITransport, AsyncClient

# Use an isolated temp SQLite database for tests
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp_db.name}"
os.environ["DATASETS_DIR"] = tempfile.mkdtemp()
os.environ["CHECKPOINTS_DIR"] = tempfile.mkdtemp()

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402


@pytest.mark.asyncio
async def test_full_api_workflow():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Health
        h = await client.get("/api/v1/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        # 2. Register user A
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Test Patient",
                "email": "patient@example.com",
                "password": "StrongPassword123!",
                "role": "patient",
            },
        )
        assert reg.status_code == 201
        token_a = reg.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # 3. Create profile
        prof = await client.post(
            "/api/v1/profiles",
            headers=headers_a,
            json={"display_name": "Patient Profile", "preferred_language": "en", "preferred_hand": "right"},
        )
        assert prof.status_code == 201
        profile_id = prof.json()["id"]

        # 4. Register user B and verify authorization isolation
        reg_b = await client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Unrelated Caregiver",
                "email": "other@example.com",
                "password": "StrongPassword123!",
                "role": "caregiver",
            },
        )
        assert reg_b.status_code == 201
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
        denied = await client.get(f"/api/v1/profiles/{profile_id}", headers=headers_b)
        assert denied.status_code == 403

        # 5. Create gesture & upload recording
        g = await client.post(
            f"/api/v1/profiles/{profile_id}/gestures",
            headers=headers_a,
            json={
                "name": "Open Palm",
                "phrase": "Hello",
                "gesture_type": "static",
                "category": "greeting",
                "preferred_hand": "right",
                "requires_confirmation": False,
            },
        )
        assert g.status_code == 201
        gesture_id = g.json()["id"]

        landmarks = [{"x": 0.1 * (i % 5), "y": 0.2, "z": 0.0} for i in range(21)]
        rec = await client.post(
            f"/api/v1/gestures/{gesture_id}/recordings",
            headers=headers_a,
            json={
                "session_id": "sess_1",
                "landmark_sequence": [{"landmarks": landmarks} for _ in range(15)],
                "frame_timestamps": [float(i) * 0.1 for i in range(15)],
                "handedness": "right",
                "is_neutral": False,
                "duration_ms": 1500,
            },
        )
        assert rec.status_code == 201
        assert rec.json()["frame_count"] == 15

        # 6. Create manual communication event & submit feedback
        comm = await client.post(
            "/api/v1/communications",
            headers=headers_a,
            json={
                "profile_id": profile_id,
                "spoken_phrase": "I need water.",
                "recognition_status": "manual",
            },
        )
        assert comm.status_code == 201
        event_id = comm.json()["id"]

        fb = await client.patch(
            f"/api/v1/communications/{event_id}/feedback",
            headers=headers_a,
            json={"user_feedback": "correct"},
        )
        assert fb.status_code == 200
        assert fb.json()["user_feedback"] == "correct"

        # 7. Analytics & Dashboard
        analytics = await client.get(f"/api/v1/profiles/{profile_id}/analytics", headers=headers_a)
        assert analytics.status_code == 200
        assert analytics.json()["total_communications"] == 1

        dash = await client.get(f"/api/v1/profiles/{profile_id}/dashboard", headers=headers_a)
        assert dash.status_code == 200
        assert dash.json()["gesture_count"] == 1
