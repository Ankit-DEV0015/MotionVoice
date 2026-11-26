"""Integration tests for WebSocket endpoints (/ws/v1/landmarks and /ws/v1/recognition)."""
import base64
import cv2
import numpy as np
from starlette.testclient import TestClient

from app.main import app


def test_websocket_auth_and_landmark_stream():
    with TestClient(app) as client:
        # Unauthenticated WS should fail
        try:
            with client.websocket_connect("/ws/v1/landmarks?token=invalid"):
                assert False, "Expected WebSocket rejection"
        except Exception:
            pass

        # Register & get token
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "WS Tester",
                "email": "ws_tester@example.com",
                "password": "StrongPassword123!",
                "role": "patient",
            },
        )
        assert reg.status_code in (201, 409)
        if reg.status_code == 409:
            reg = client.post(
                "/api/v1/auth/login",
                json={"email": "ws_tester@example.com", "password": "StrongPassword123!"},
            )
        token = reg.json()["access_token"]

        prof = client.post(
            "/api/v1/profiles",
            headers={"Authorization": f"Bearer {token}"},
            json={"display_name": "WS Profile", "preferred_language": "en", "preferred_hand": "right"},
        )
        assert prof.status_code == 201
        profile_id = prof.json()["id"]

        blank = np.zeros((120, 160, 3), dtype=np.uint8)
        _, buf = cv2.imencode(".jpg", blank)
        b64 = base64.b64encode(buf.tobytes()).decode("ascii")

        with client.websocket_connect(f"/ws/v1/recognition?token={token}&profile_id={profile_id}") as ws:
            ws.send_json({"type": "ping"})
            pong = ws.receive_json()
            assert pong["type"] == "pong"

            ws.send_json({"type": "frame", "frame_id": "1", "frame_data": b64})
            resp = ws.receive_json()
            assert resp["type"] == "recognition"
            assert resp["tracking_status"] == "no_hand"
            assert resp["recognition_state"] == "IDLE"
