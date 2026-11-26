"""Communication profiles routes."""
from __future__ import annotations

import json
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import (
    CommunicationProfile,
    CaregiverPermission,
    Gesture,
    ModelVersion,
    CommunicationEvent,
    RecognitionSettings,
    TrainingJob,
    TrainingStatus,
)
from app.schemas import ProfileCreate, ProfileOut, ProfileUpdate, DashboardOut
from app.api.dependencies import CurrentUser, get_profile_with_access

router = APIRouter(prefix="/profiles", tags=["profiles"])


async def _enrich_profile(profile: CommunicationProfile, db: AsyncSession) -> ProfileOut:
    gesture_count_result = await db.execute(
        select(func.count()).where(Gesture.profile_id == profile.id)
    )
    gesture_count = gesture_count_result.scalar() or 0

    active_model_result = await db.execute(
        select(ModelVersion.version).where(
            ModelVersion.profile_id == profile.id,
            ModelVersion.is_active == True
        )
    )
    active_version = active_model_result.scalar_one_or_none()

    acc_settings = None
    if profile.accessibility_settings:
        try:
            acc_settings = json.loads(profile.accessibility_settings)
        except Exception:
            pass

    return ProfileOut(
        id=profile.id,
        owner_user_id=profile.owner_user_id,
        display_name=profile.display_name,
        preferred_language=profile.preferred_language,
        preferred_hand=profile.preferred_hand,
        accessibility_settings=acc_settings,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        gesture_count=gesture_count,
        active_model_version=active_version,
    )


@router.get("", response_model=List[ProfileOut])
async def list_profiles(current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]):
    # Return owned profiles + profiles where current user has caregiver access
    owned = await db.execute(
        select(CommunicationProfile).where(CommunicationProfile.owner_user_id == current_user.id)
    )
    profiles = list(owned.scalars().all())

    caregiver_perm = await db.execute(
        select(CommunicationProfile)
        .join(CaregiverPermission, CaregiverPermission.profile_id == CommunicationProfile.id)
        .where(CaregiverPermission.caregiver_id == current_user.id)
    )
    for p in caregiver_perm.scalars().all():
        if p.id not in {pr.id for pr in profiles}:
            profiles.append(p)

    return [await _enrich_profile(p, db) for p in profiles]


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
async def create_profile(
    payload: ProfileCreate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = CommunicationProfile(
        owner_user_id=current_user.id,
        display_name=payload.display_name,
        preferred_language=payload.preferred_language,
        preferred_hand=payload.preferred_hand,
    )
    if payload.accessibility_settings:
        profile.accessibility_settings = json.dumps(payload.accessibility_settings)
    db.add(profile)

    # Create default recognition settings
    settings_obj = RecognitionSettings(profile=profile)
    db.add(settings_obj)

    await db.commit()
    await db.refresh(profile)
    return await _enrich_profile(profile, db)


@router.get("/{profile_id}", response_model=ProfileOut)
async def get_profile(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = await get_profile_with_access(profile_id, current_user, db)
    return await _enrich_profile(profile, db)


@router.patch("/{profile_id}", response_model=ProfileOut)
async def update_profile(
    profile_id: str,
    payload: ProfileUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    profile = await get_profile_with_access(profile_id, current_user, db)
    if payload.display_name is not None:
        profile.display_name = payload.display_name
    if payload.preferred_language is not None:
        profile.preferred_language = payload.preferred_language
    if payload.preferred_hand is not None:
        profile.preferred_hand = payload.preferred_hand
    if payload.accessibility_settings is not None:
        profile.accessibility_settings = json.dumps(payload.accessibility_settings)
    await db.commit()
    await db.refresh(profile)
    return await _enrich_profile(profile, db)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(
        select(CommunicationProfile).where(
            CommunicationProfile.id == profile_id,
            CommunicationProfile.owner_user_id == current_user.id,
        )
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found or not owned by you")
    await db.delete(profile)
    await db.commit()
