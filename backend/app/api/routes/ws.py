"""WebSocket routes for real-time hand tracking and gesture recognition."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import (
    CaregiverPermission,
    CommunicationEvent,
    CommunicationProfile,
    Gesture,
    ModelVersion,
    PermissionStatus,
    RecognitionSettings,
    RecognitionStatus,
    User,
)
from app.recognition.session_manager import RecognitionSession
from app.security import decode_access_token

router = APIRouter(tags=["websocket"])
settings = get_settings()


async def _authenticate_ws(token: str, profile_id: str) -> Optional[dict]:
    """Validate JWT and profile access for WebSocket."""
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            return None
    except ValueError:
        return None

    async with AsyncSessionLocal() as db:
        user_res = await db.execute(select(User).where(User.id == user_id, User.is_active == True))
        user = user_res.scalar_one_or_none()
        if not user:
            return None

        prof_res = await db.execute(
            select(CommunicationProfile).where(CommunicationProfile.id == profile_id)
        )
        profile = prof_res.scalar_one_or_none()
        if not profile:
            return None

        if profile.owner_user_id != user.id:
            perm_res = await db.execute(
                select(CaregiverPermission).where(
                    CaregiverPermission.caregiver_id == user.id,
                    CaregiverPermission.profile_id == profile_id,
                    CaregiverPermission.status == PermissionStatus.active,
                )
            )
            if not perm_res.scalar_one_or_none():
                return None

        # Load gestures
        gestures_res = await db.execute(
            select(Gesture).where(Gesture.profile_id == profile_id, Gesture.enabled == True)
        )
        gestures = gestures_res.scalars().all()
        gesture_to_phrase = {g.name: g.phrase for g in gestures}
        gesture_id_map = {g.name: g.id for g in gestures}

        # Load recognition settings
        settings_res = await db.execute(
            select(RecognitionSettings).where(RecognitionSettings.profile_id == profile_id)
        )
        rec_settings = settings_res.scalar_one_or_none()
        rec_config = {
            "confidence_threshold": rec_settings.confidence_threshold if rec_settings else 0.85,
            "probability_margin": rec_settings.probability_margin if rec_settings else 0.15,
            "stability_duration_ms": rec_settings.stability_duration_ms if rec_settings else 500,
            "cooldown_ms": rec_settings.cooldown_ms if rec_settings else 2000,
            "smoothing_enabled": rec_settings.smoothing_enabled if rec_settings else True,
            "smoothing_alpha": rec_settings.smoothing_alpha if rec_settings else 0.7,
        }

        # Load active model
        model_res = await db.execute(
            select(ModelVersion).where(
                ModelVersion.profile_id == profile_id,
                ModelVersion.is_active == True,
            )
        )
        active_model = model_res.scalar_one_or_none()

        return {
            "user_id": user.id,
            "profile_id": profile_id,
            "gesture_to_phrase": gesture_to_phrase,
            "gesture_id_map": gesture_id_map,
            "rec_config": rec_config,
            "model_id": active_model.id if active_model else None,
            "model_version": active_model.version if active_model else None,
            "model_checkpoint": active_model.checkpoint_path if active_model else None,
            "model_architecture": active_model.architecture if active_model else None,
            "preprocessing_config": active_model.get_preprocessing_config() if active_model else {},
        }


@router.websocket("/ws/v1/recognition")
async def recognition_ws(
    websocket: WebSocket,
    token: str = Query(...),
    profile_id: str = Query(...),
):
    ctx = await _authenticate_ws(token, profile_id)
    if ctx is None:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    await websocket.accept()

    session = RecognitionSession(
        profile_id=profile_id,
        gesture_to_phrase=ctx["gesture_to_phrase"],
        recognition_config=ctx["rec_config"],
        model_checkpoint=ctx["model_checkpoint"],
        model_architecture=ctx["model_architecture"],
        preprocessing_config=ctx["preprocessing_config"],
    )

    processing_lock = asyncio.Lock()

    try:
        while True:
            raw_msg = await websocket.receive_text()
            try:
                msg = json.loads(raw_msg)
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "detail": "Invalid JSON"})
                continue

            msg_type = msg.get("type", "frame")

            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": time.time()})
                continue

            if msg_type == "config_update":
                session.update_config(msg.get("config", {}))
                await websocket.send_json({"type": "config_ack"})
                continue

            if msg_type == "frame":
                # Backpressure: skip frame if currently processing
                if processing_lock.locked():
                    await websocket.send_json({
                        "type": "dropped",
                        "frame_id": msg.get("frame_id"),
                        "reason": "backpressure",
                    })
                    continue

                async with processing_lock:
                    frame_data = msg.get("frame_data", "")
                    result = await asyncio.to_thread(
                        _sync_process_frame, session, frame_data
                    )
                    result["frame_id"] = msg.get("frame_id", result["frame_id"])
                    result["model_version"] = ctx["model_version"]
                    pred_name = result.get("predicted_gesture")
                    if pred_name:
                        result["predicted_gesture_id"] = ctx["gesture_id_map"].get(pred_name)

                    # Persist confirmed event
                    if result.get("confirmed_phrase"):
                        async with AsyncSessionLocal() as db:
                            event = CommunicationEvent(
                                id=result["event_id"],
                                profile_id=profile_id,
                                gesture_id=ctx["gesture_id_map"].get(pred_name) if pred_name else None,
                                model_version_id=ctx["model_id"],
                                spoken_phrase=result["confirmed_phrase"],
                                confidence=result.get("confidence"),
                                inference_latency_ms=result.get("inference_latency_ms"),
                                recognition_status=RecognitionStatus.confirmed,
                            )
                            db.add(event)
                            await db.commit()

                    await websocket.send_json(result)

    except WebSocketDisconnect:
        pass
    finally:
        session.close()


@router.websocket("/ws/v1/landmarks")
async def landmarks_ws(
    websocket: WebSocket,
    token: str = Query(...),
):
    """Lightweight WebSocket for extracting MediaPipe hand landmarks during gesture recording."""
    try:
        payload = decode_access_token(token)
        if not payload.get("sub"):
            await websocket.close(code=4001, reason="Unauthorized")
            return
    except ValueError:
        await websocket.close(code=4001, reason="Unauthorized")
        return

    await websocket.accept()
    from app.computer_vision.hand_tracker import HandTracker
    tracker = HandTracker(max_num_hands=1)
    lock = asyncio.Lock()

    try:
        while True:
            raw_msg = await websocket.receive_text()
            msg = json.loads(raw_msg)
            if msg.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            if lock.locked():
                continue
            async with lock:
                frame_data = msg.get("frame_data", "")
                res = await asyncio.to_thread(tracker.process_base64_frame, frame_data)
                await websocket.send_json({
                    "type": "landmarks",
                    "frame_id": msg.get("frame_id"),
                    "timestamp": time.time(),
                    "tracking_status": res.get("tracking_status", "no_hand"),
                    "landmarks": res.get("landmarks", []),
                    "handedness": res.get("handedness", []),
                    "inference_ms": res.get("inference_ms", 0),
                })
    except WebSocketDisconnect:
        pass
    finally:
        tracker.close()


def _sync_process_frame(session: RecognitionSession, frame_data: str) -> dict:
    """Run synchronous CV/ML pipeline inside worker thread."""
    import asyncio
    # Call underlying synchronous steps
    t0 = time.perf_counter()
    frame_id = str(session._frame_count)
    session._frame_count += 1
    timestamp = time.time()

    tracking_result = session._hand_tracker.process_base64_frame(frame_data)
    tracking_status = tracking_result.get("tracking_status", "no_hand")
    landmarks = tracking_result.get("landmarks", [])

    frame_dict = {
        "landmarks": landmarks[0] if landmarks else [],
        "timestamp": timestamp,
    }
    session._frame_window.append(frame_dict)

    normalized_landmarks = None
    if landmarks:
        normalized_landmarks = [
            {"x": lm["x"], "y": lm["y"], "z": lm["z"]}
            for lm in landmarks[0]
        ]

    prediction = None
    now = time.perf_counter()
    if (
        session._inference_engine is not None
        and tracking_status == "tracking"
        and (now - session._last_inference_time) >= session._inference_interval
        and len(session._frame_window) >= 10
    ):
        try:
            prediction = session._inference_engine.predict(list(session._frame_window))
            session._last_inference_time = now
        except Exception:
            prediction = None

    intent_result = session._intent_engine.update(tracking_status, prediction, time.monotonic())
    total_ms = int((time.perf_counter() - t0) * 1000)

    return {
        "type": "recognition",
        "frame_id": frame_id,
        "timestamp": timestamp,
        "tracking_status": tracking_status,
        "hand_landmarks": normalized_landmarks,
        "predicted_gesture": intent_result.get("predicted_gesture"),
        "predicted_gesture_id": None,
        "confidence": intent_result.get("confidence"),
        "probability_margin": intent_result.get("probability_margin"),
        "recognition_state": intent_result.get("recognition_state", "IDLE"),
        "confirmed_phrase": intent_result.get("confirmed_phrase"),
        "event_id": intent_result.get("event_id"),
        "model_version": "active",
        "inference_latency_ms": intent_result.get("inference_ms") or total_ms,
        "rejection_reason": intent_result.get("rejection_reason"),
    }
