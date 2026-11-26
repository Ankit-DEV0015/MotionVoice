"""Caregiver access management routes."""
from __future__ import annotations

from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import CurrentUser, get_profile_with_access
from app.database import get_db
from app.models import (
    CaregiverPermission,
    CommunicationProfile,
    PermissionLevel,
    PermissionStatus,
    User,
)

router = APIRouter(tags=["caregivers"])


class GrantCaregiverRequest(BaseModel):
    caregiver_email: EmailStr
    permission_level: str = "write"


@router.get("/profiles/{profile_id}/caregivers")
async def list_caregivers(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    res = await db.execute(
        select(CaregiverPermission, User)
        .join(User, CaregiverPermission.caregiver_id == User.id)
        .where(CaregiverPermission.profile_id == profile_id)
    )
    out = []
    for perm, user in res.all():
        out.append({
            "id": perm.id,
            "caregiver_id": user.id,
            "caregiver_name": user.full_name,
            "caregiver_email": user.email,
            "permission_level": perm.permission_level.value,
            "status": perm.status.value,
            "created_at": perm.created_at.isoformat(),
        })
    return out


@router.post("/profiles/{profile_id}/caregivers", status_code=status.HTTP_201_CREATED)
async def grant_caregiver(
    profile_id: str,
    payload: GrantCaregiverRequest,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    prof_res = await db.execute(
        select(CommunicationProfile).where(
            CommunicationProfile.id == profile_id,
            CommunicationProfile.owner_user_id == current_user.id,
        )
    )
    if not prof_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only profile owner can grant caregiver access")

    user_res = await db.execute(select(User).where(User.email == payload.caregiver_email))
    caregiver = user_res.scalar_one_or_none()
    if not caregiver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Caregiver user not found")

    existing = await db.execute(
        select(CaregiverPermission).where(
            CaregiverPermission.profile_id == profile_id,
            CaregiverPermission.caregiver_id == caregiver.id,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Permission already exists")

    perm = CaregiverPermission(
        caregiver_id=caregiver.id,
        profile_id=profile_id,
        permission_level=PermissionLevel(payload.permission_level),
        status=PermissionStatus.active,
    )
    db.add(perm)
    await db.commit()
    await db.refresh(perm)
    return {"id": perm.id, "caregiver_email": caregiver.email, "status": perm.status.value}


@router.delete("/caregivers/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_caregiver(
    permission_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    res = await db.execute(select(CaregiverPermission).where(CaregiverPermission.id == permission_id))
    perm = res.scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission not found")
    prof_res = await db.execute(
        select(CommunicationProfile).where(
            CommunicationProfile.id == perm.profile_id,
            CommunicationProfile.owner_user_id == current_user.id,
        )
    )
    if not prof_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only profile owner can revoke access")
    await db.delete(perm)
    await db.commit()
