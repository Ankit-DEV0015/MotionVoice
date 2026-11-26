"""Communication events and analytics routes."""
from __future__ import annotations

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import (
    CommunicationEvent,
    RecognitionSettings,
    RecognitionStatus,
    UserFeedback,
)
from app.schemas import (
    CommunicationEventCreate,
    CommunicationEventOut,
    FeedbackUpdate,
    RecognitionSettingsOut,
    RecognitionSettingsUpdate,
    AnalyticsOut,
)
from app.api.dependencies import CurrentUser, get_profile_with_access

router = APIRouter(tags=["communication"])


@router.get("/profiles/{profile_id}/communications", response_model=List[CommunicationEventOut])
async def list_communications(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(
        select(CommunicationEvent)
        .where(CommunicationEvent.profile_id == profile_id)
        .order_by(desc(CommunicationEvent.created_at))
        .limit(limit)
        .offset(offset)
    )
    return [CommunicationEventOut.model_validate(e) for e in result.scalars().all()]


@router.post("/communications", response_model=CommunicationEventOut, status_code=status.HTTP_201_CREATED)
async def create_communication(
    payload: CommunicationEventCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(payload.profile_id, current_user, db)
    event = CommunicationEvent(
        profile_id=payload.profile_id,
        gesture_id=payload.gesture_id,
        model_version_id=payload.model_version_id,
        spoken_phrase=payload.spoken_phrase,
        confidence=payload.confidence,
        inference_latency_ms=payload.inference_latency_ms,
        recognition_status=RecognitionStatus(payload.recognition_status),
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return CommunicationEventOut.model_validate(event)


@router.patch("/communications/{event_id}/feedback", response_model=CommunicationEventOut)
async def submit_feedback(
    event_id: str,
    payload: FeedbackUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(CommunicationEvent).where(CommunicationEvent.id == event_id))
    event = result.scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    await get_profile_with_access(event.profile_id, current_user, db)
    event.user_feedback = UserFeedback(payload.user_feedback)
    await db.commit()
    await db.refresh(event)
    return CommunicationEventOut.model_validate(event)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

@router.get("/profiles/{profile_id}/settings", response_model=RecognitionSettingsOut)
async def get_settings(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(
        select(RecognitionSettings).where(RecognitionSettings.profile_id == profile_id)
    )
    settings_obj = result.scalar_one_or_none()
    if settings_obj is None:
        # Create defaults
        settings_obj = RecognitionSettings(profile_id=profile_id)
        db.add(settings_obj)
        await db.commit()
        await db.refresh(settings_obj)
    return RecognitionSettingsOut.model_validate(settings_obj)


@router.patch("/profiles/{profile_id}/settings", response_model=RecognitionSettingsOut)
async def update_settings(
    profile_id: str,
    payload: RecognitionSettingsUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(
        select(RecognitionSettings).where(RecognitionSettings.profile_id == profile_id)
    )
    settings_obj = result.scalar_one_or_none()
    if settings_obj is None:
        settings_obj = RecognitionSettings(profile_id=profile_id)
        db.add(settings_obj)

    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(settings_obj, field, value)

    await db.commit()
    await db.refresh(settings_obj)
    return RecognitionSettingsOut.model_validate(settings_obj)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@router.get("/profiles/{profile_id}/analytics", response_model=AnalyticsOut)
async def get_analytics(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)

    all_events_result = await db.execute(
        select(CommunicationEvent).where(CommunicationEvent.profile_id == profile_id)
    )
    events = all_events_result.scalars().all()

    total = len(events)
    confirmed = sum(1 for e in events if e.recognition_status.value == "confirmed")
    rejected = sum(1 for e in events if e.recognition_status.value == "rejected")
    manual = sum(1 for e in events if e.recognition_status.value == "manual")

    confidences = [e.confidence for e in events if e.confidence is not None]
    latencies = [e.inference_latency_ms for e in events if e.inference_latency_ms is not None]

    avg_confidence = sum(confidences) / len(confidences) if confidences else None
    avg_latency = sum(latencies) / len(latencies) if latencies else None
    p95_latency = None
    if latencies:
        sorted_lat = sorted(latencies)
        idx = int(0.95 * len(sorted_lat))
        p95_latency = float(sorted_lat[min(idx, len(sorted_lat) - 1)])

    # Most used phrases
    phrase_counts: dict = {}
    for e in events:
        phrase_counts[e.spoken_phrase] = phrase_counts.get(e.spoken_phrase, 0) + 1
    most_used = sorted(phrase_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Feedback summary
    feedback_summary = {"correct": 0, "incorrect": 0, "unintended": 0}
    for e in events:
        if e.user_feedback:
            feedback_summary[e.user_feedback.value] = feedback_summary.get(e.user_feedback.value, 0) + 1

    # Daily activity (last 30 days)
    from collections import defaultdict
    daily: dict = defaultdict(int)
    for e in events:
        day = e.created_at.strftime("%Y-%m-%d")
        daily[day] += 1
    daily_activity = [{"date": k, "count": v} for k, v in sorted(daily.items())[-30:]]

    return AnalyticsOut(
        total_communications=total,
        confirmed_communications=confirmed,
        rejected_attempts=rejected,
        manual_communications=manual,
        avg_confidence=avg_confidence,
        avg_latency_ms=avg_latency,
        p95_latency_ms=p95_latency,
        most_used_phrases=[{"phrase": p, "count": c} for p, c in most_used],
        feedback_summary=feedback_summary,
        daily_activity=daily_activity,
    )
