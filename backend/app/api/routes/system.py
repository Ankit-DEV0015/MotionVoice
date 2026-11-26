"""System health, readiness, and dashboard summary routes."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, get_profile_with_access
from app.api.routes.profiles import _enrich_profile
from app.database import get_db
from app.models import (
    CommunicationEvent,
    Gesture,
    ModelVersion,
    RecognitionStatus,
    TrainingJob,
)
from app.schemas import DashboardOut

router = APIRouter(tags=["system"])


@router.get("/health")
async def health():
    return {"status": "ok", "service": "motionvoice-api"}


@router.get("/ready")
async def ready(db: Annotated[AsyncSession, Depends(get_db)]):
    await db.execute(select(1))
    return {"status": "ready", "database": "connected"}


@router.get("/profiles/{profile_id}/dashboard", response_model=DashboardOut)
async def get_dashboard(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = await get_profile_with_access(profile_id, current_user, db)
    profile_out = await _enrich_profile(profile, db)

    gesture_count_res = await db.execute(
        select(func.count()).where(Gesture.profile_id == profile_id)
    )
    gesture_count = gesture_count_res.scalar() or 0

    job_res = await db.execute(
        select(TrainingJob)
        .where(TrainingJob.profile_id == profile_id)
        .order_by(desc(TrainingJob.created_at))
        .limit(1)
    )
    latest_job = job_res.scalar_one_or_none()

    last_event_res = await db.execute(
        select(CommunicationEvent)
        .where(CommunicationEvent.profile_id == profile_id)
        .order_by(desc(CommunicationEvent.created_at))
        .limit(1)
    )
    last_event = last_event_res.scalar_one_or_none()

    total_comm_res = await db.execute(
        select(func.count()).where(
            CommunicationEvent.profile_id == profile_id,
            CommunicationEvent.recognition_status == RecognitionStatus.confirmed,
        )
    )
    total_communications = total_comm_res.scalar() or 0

    avg_lat_res = await db.execute(
        select(func.avg(CommunicationEvent.inference_latency_ms)).where(
            CommunicationEvent.profile_id == profile_id,
            CommunicationEvent.inference_latency_ms.is_not(None),
        )
    )
    avg_latency = avg_lat_res.scalar()

    active_model_res = await db.execute(
        select(ModelVersion).where(
            ModelVersion.profile_id == profile_id,
            ModelVersion.is_active == True,
        )
    )
    active_model = active_model_res.scalar_one_or_none()

    return DashboardOut(
        profile=profile_out,
        gesture_count=gesture_count,
        training_status=latest_job.status.value if latest_job else "none",
        last_recognized_phrase=last_event.spoken_phrase if last_event else None,
        total_communications=total_communications,
        avg_latency_ms=float(avg_latency) if avg_latency is not None else None,
        camera_ready=True,
        active_model_version=active_model.version if active_model else None,
        active_model_id=active_model.id if active_model else None,
    )
