"""Gestures and recordings routes."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Annotated, List

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Gesture, GestureRecording, CommunicationProfile
from app.schemas import (
    GestureCreate, GestureOut, GestureUpdate,
    RecordingUpload, RecordingOut, DatasetQuality,
)
from app.api.dependencies import CurrentUser, get_profile_with_access

router = APIRouter(tags=["gestures"])
settings = get_settings()


async def _gesture_out(gesture: Gesture, db: AsyncSession) -> GestureOut:
    count_result = await db.execute(
        select(func.count()).where(GestureRecording.gesture_id == gesture.id)
    )
    count = count_result.scalar() or 0
    return GestureOut(
        id=gesture.id,
        profile_id=gesture.profile_id,
        name=gesture.name,
        phrase=gesture.phrase,
        description=gesture.description,
        gesture_type=gesture.gesture_type.value,
        category=gesture.category,
        preferred_hand=gesture.preferred_hand,
        requires_confirmation=gesture.requires_confirmation,
        enabled=gesture.enabled,
        recording_count=count,
        created_at=gesture.created_at,
        updated_at=gesture.updated_at,
    )


# ---------------------------------------------------------------------------
# Gesture CRUD
# ---------------------------------------------------------------------------

@router.get("/profiles/{profile_id}/gestures", response_model=List[GestureOut])
async def list_gestures(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(select(Gesture).where(Gesture.profile_id == profile_id))
    gestures = result.scalars().all()
    return [await _gesture_out(g, db) for g in gestures]


@router.post("/profiles/{profile_id}/gestures", response_model=GestureOut, status_code=status.HTTP_201_CREATED)
async def create_gesture(
    profile_id: str,
    payload: GestureCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    from app.models import GestureType
    gesture = Gesture(
        profile_id=profile_id,
        name=payload.name,
        phrase=payload.phrase,
        description=payload.description,
        gesture_type=GestureType(payload.gesture_type),
        category=payload.category,
        preferred_hand=payload.preferred_hand,
        requires_confirmation=payload.requires_confirmation,
    )
    db.add(gesture)
    await db.commit()
    await db.refresh(gesture)
    return await _gesture_out(gesture, db)


@router.patch("/gestures/{gesture_id}", response_model=GestureOut)
async def update_gesture(
    gesture_id: str,
    payload: GestureUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Gesture).where(Gesture.id == gesture_id))
    gesture = result.scalar_one_or_none()
    if gesture is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gesture not found")
    await get_profile_with_access(gesture.profile_id, current_user, db)

    if payload.name is not None:
        gesture.name = payload.name
    if payload.phrase is not None:
        gesture.phrase = payload.phrase
    if payload.description is not None:
        gesture.description = payload.description
    if payload.enabled is not None:
        gesture.enabled = payload.enabled
    if payload.requires_confirmation is not None:
        gesture.requires_confirmation = payload.requires_confirmation
    if payload.gesture_type is not None:
        from app.models import GestureType
        gesture.gesture_type = GestureType(payload.gesture_type)
    if payload.category is not None:
        gesture.category = payload.category

    await db.commit()
    await db.refresh(gesture)
    return await _gesture_out(gesture, db)


@router.delete("/gestures/{gesture_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_gesture(
    gesture_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Gesture).where(Gesture.id == gesture_id))
    gesture = result.scalar_one_or_none()
    if gesture is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gesture not found")
    await get_profile_with_access(gesture.profile_id, current_user, db)
    await db.delete(gesture)
    await db.commit()


# ---------------------------------------------------------------------------
# Recording endpoints
# ---------------------------------------------------------------------------

@router.post("/gestures/{gesture_id}/recordings", response_model=RecordingOut, status_code=status.HTTP_201_CREATED)
async def upload_recording(
    gesture_id: str,
    payload: RecordingUpload,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Gesture).where(Gesture.id == gesture_id))
    gesture = result.scalar_one_or_none()
    if gesture is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gesture not found")
    await get_profile_with_access(gesture.profile_id, current_user, db)

    # Validate landmark data
    if len(payload.landmark_sequence) == 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Empty landmark sequence")

    # Compute tracking quality
    total_frames = len(payload.landmark_sequence)
    frames_with_hand = sum(1 for f in payload.landmark_sequence if f.get("landmarks") and len(f["landmarks"]) > 0)
    tracking_quality = frames_with_hand / total_frames if total_frames > 0 else 0.0

    # Save landmark sequence to file
    recording_id = str(uuid.uuid4())
    profile_dir = settings.datasets_path / gesture.profile_id / gesture_id
    profile_dir.mkdir(parents=True, exist_ok=True)
    file_path = profile_dir / f"{recording_id}.npy"

    # Serialize sequence as numpy array
    sequence_data = {
        "recording_id": recording_id,
        "gesture_id": gesture_id,
        "session_id": payload.session_id,
        "landmark_sequence": payload.landmark_sequence,
        "frame_timestamps": payload.frame_timestamps,
        "handedness": payload.handedness,
        "is_neutral": payload.is_neutral,
    }
    np.save(str(file_path), sequence_data, allow_pickle=True)

    recording = GestureRecording(
        id=recording_id,
        gesture_id=gesture_id,
        profile_id=gesture.profile_id,
        session_id=payload.session_id,
        landmark_file_path=str(file_path),
        frame_count=total_frames,
        duration_ms=payload.duration_ms,
        tracking_quality=tracking_quality,
        handedness=payload.handedness,
        is_neutral=payload.is_neutral,
    )
    db.add(recording)
    await db.commit()
    await db.refresh(recording)
    return RecordingOut.model_validate(recording)


@router.get("/gestures/{gesture_id}/recordings", response_model=List[RecordingOut])
async def list_recordings(
    gesture_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(Gesture).where(Gesture.id == gesture_id))
    gesture = result.scalar_one_or_none()
    if gesture is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gesture not found")
    await get_profile_with_access(gesture.profile_id, current_user, db)

    recs = await db.execute(select(GestureRecording).where(GestureRecording.gesture_id == gesture_id))
    return [RecordingOut.model_validate(r) for r in recs.scalars().all()]


@router.delete("/recordings/{recording_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_recording(
    recording_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(GestureRecording).where(GestureRecording.id == recording_id))
    recording = result.scalar_one_or_none()
    if recording is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found")
    await get_profile_with_access(recording.profile_id, current_user, db)

    # Delete file
    try:
        Path(recording.landmark_file_path).unlink(missing_ok=True)
    except Exception:
        pass
    await db.delete(recording)
    await db.commit()


@router.get("/profiles/{profile_id}/dataset/quality", response_model=DatasetQuality)
async def dataset_quality(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)

    gestures_result = await db.execute(
        select(Gesture).where(Gesture.profile_id == profile_id, Gesture.enabled == True)
    )
    gestures = gestures_result.scalars().all()

    gesture_counts: dict = {}
    total_recordings = 0
    total_frames = 0
    frames_with_hand = 0
    neutral_count = 0
    warnings = []
    errors = []

    for g in gestures:
        recs_result = await db.execute(
            select(GestureRecording).where(
                GestureRecording.gesture_id == g.id,
                GestureRecording.is_neutral == False
            )
        )
        recs = recs_result.scalars().all()
        gesture_counts[g.name] = len(recs)
        total_recordings += len(recs)
        for r in recs:
            total_frames += r.frame_count
            frames_with_hand += int(r.frame_count * r.tracking_quality)

        if len(recs) < 10:
            errors.append(f"Gesture '{g.name}' has only {len(recs)} recordings (minimum 10 recommended)")
        elif len(recs) < 20:
            warnings.append(f"Gesture '{g.name}' has only {len(recs)} recordings (20–30 recommended for best results)")

    # Neutral recordings (special gesture with is_neutral=True)
    neutral_result = await db.execute(
        select(func.count()).where(
            GestureRecording.profile_id == profile_id,
            GestureRecording.is_neutral == True,
        )
    )
    neutral_count = neutral_result.scalar() or 0
    if neutral_count < 10:
        warnings.append(f"Only {neutral_count} neutral movement recordings (10+ recommended)")

    missing_landmark_ratio = 1.0 - (frames_with_hand / total_frames) if total_frames > 0 else 1.0
    if missing_landmark_ratio > 0.3:
        warnings.append(f"High tracking loss: {missing_landmark_ratio:.1%} of frames missing hand")

    if len(gestures) < 2:
        errors.append("At least 2 gesture classes required for training")

    counts = list(gesture_counts.values())
    is_sufficient = len(errors) == 0 and len(gestures) >= 2

    return DatasetQuality(
        total_recordings=total_recordings,
        gesture_counts=gesture_counts,
        neutral_count=neutral_count,
        min_recordings_per_gesture=min(counts) if counts else 0,
        max_recordings_per_gesture=max(counts) if counts else 0,
        missing_landmark_ratio=missing_landmark_ratio,
        warnings=warnings,
        errors=errors,
        is_sufficient=is_sufficient,
    )


@router.get("/profiles/{profile_id}/dataset/export")
async def export_dataset(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    """Export all gesture metadata and landmark sequences for a profile as JSON."""
    await get_profile_with_access(profile_id, current_user, db)
    gestures_res = await db.execute(select(Gesture).where(Gesture.profile_id == profile_id))
    gestures = gestures_res.scalars().all()

    exported = []
    for g in gestures:
        recs_res = await db.execute(select(GestureRecording).where(GestureRecording.gesture_id == g.id))
        recs = recs_res.scalars().all()
        rec_items = []
        for r in recs:
            seq = []
            try:
                loaded = np.load(r.landmark_file_path, allow_pickle=True).item()
                seq = loaded.get("landmark_sequence", [])
            except Exception:
                pass
            rec_items.append({
                "id": r.id,
                "session_id": r.session_id,
                "frame_count": r.frame_count,
                "duration_ms": r.duration_ms,
                "tracking_quality": r.tracking_quality,
                "is_neutral": r.is_neutral,
                "landmark_sequence": seq,
            })
        exported.append({
            "gesture_id": g.id,
            "name": g.name,
            "phrase": g.phrase,
            "gesture_type": g.gesture_type.value,
            "recordings": rec_items,
        })
    return JSONResponse(content={"profile_id": profile_id, "gestures": exported})
