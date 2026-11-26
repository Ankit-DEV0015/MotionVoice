"""Training routes — kick off background training jobs."""
from __future__ import annotations

import asyncio
from typing import Annotated, List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import TrainingJob, TrainingStatus, ModelVersion
from app.schemas import TrainingJobOut, TrainingRequest
from app.api.dependencies import CurrentUser, get_profile_with_access
from app.workers.training_worker import run_training_job

router = APIRouter(tags=["training"])


@router.post("/profiles/{profile_id}/training", response_model=TrainingJobOut, status_code=status.HTTP_202_ACCEPTED)
async def start_training(
    profile_id: str,
    payload: TrainingRequest,
    background_tasks: BackgroundTasks,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)

    # Check if a training job is already running
    running = await db.execute(
        select(TrainingJob).where(
            TrainingJob.profile_id == profile_id,
            TrainingJob.status == TrainingStatus.running,
        )
    )
    if running.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Training job already running for this profile")

    job = TrainingJob(
        profile_id=profile_id,
        status=TrainingStatus.pending,
        total_epochs=payload.epochs,
        architecture=payload.architecture,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Schedule background training
    background_tasks.add_task(run_training_job, job.id, payload.model_dump())
    return TrainingJobOut.model_validate(job)


@router.get("/training/{job_id}", response_model=TrainingJobOut)
async def get_training_job(
    job_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training job not found")
    await get_profile_with_access(job.profile_id, current_user, db)
    return TrainingJobOut.model_validate(job)


@router.post("/training/{job_id}/cancel", response_model=TrainingJobOut)
async def cancel_training(
    job_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
    job = result.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Training job not found")
    await get_profile_with_access(job.profile_id, current_user, db)

    if job.status not in [TrainingStatus.pending, TrainingStatus.running]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Job is not cancellable")
    job.status = TrainingStatus.cancelled
    await db.commit()
    await db.refresh(job)
    return TrainingJobOut.model_validate(job)


@router.get("/profiles/{profile_id}/training", response_model=List[TrainingJobOut])
async def list_training_jobs(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(
        select(TrainingJob).where(TrainingJob.profile_id == profile_id).order_by(TrainingJob.created_at.desc())
    )
    return [TrainingJobOut.model_validate(j) for j in result.scalars().all()]


# ---------------------------------------------------------------------------
# Model management
# ---------------------------------------------------------------------------

@router.get("/profiles/{profile_id}/models", response_model=List[dict])
async def list_models(
    profile_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await get_profile_with_access(profile_id, current_user, db)
    result = await db.execute(
        select(ModelVersion).where(ModelVersion.profile_id == profile_id).order_by(ModelVersion.created_at.desc())
    )
    models = result.scalars().all()
    out = []
    for m in models:
        out.append({
            "id": m.id,
            "version": m.version,
            "architecture": m.architecture,
            "is_active": m.is_active,
            "num_classes": m.num_classes,
            "evaluation_metrics": m.get_evaluation_metrics(),
            "class_mapping": m.get_class_mapping(),
            "dataset_version": m.dataset_version,
            "created_at": m.created_at.isoformat(),
        })
    return out


@router.get("/models/{model_id}/metrics")
async def get_model_metrics(
    model_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(ModelVersion).where(ModelVersion.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    await get_profile_with_access(model.profile_id, current_user, db)
    return {
        "id": model.id,
        "version": model.version,
        "architecture": model.architecture,
        "evaluation_metrics": model.get_evaluation_metrics(),
        "class_mapping": model.get_class_mapping(),
        "preprocessing_config": model.get_preprocessing_config(),
        "is_active": model.is_active,
        "num_classes": model.num_classes,
        "created_at": model.created_at.isoformat(),
    }


@router.post("/models/{model_id}/activate")
async def activate_model(
    model_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(ModelVersion).where(ModelVersion.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    await get_profile_with_access(model.profile_id, current_user, db)

    # Deactivate all other models for this profile
    all_models = await db.execute(
        select(ModelVersion).where(ModelVersion.profile_id == model.profile_id)
    )
    for m in all_models.scalars().all():
        m.is_active = False
    model.is_active = True
    await db.commit()
    return {"message": f"Model {model.version} activated", "model_id": model_id}


@router.delete("/models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(
    model_id: str,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    result = await db.execute(select(ModelVersion).where(ModelVersion.id == model_id))
    model = result.scalar_one_or_none()
    if model is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")
    await get_profile_with_access(model.profile_id, current_user, db)
    if model.is_active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot delete active model. Activate another model first.")
    await db.delete(model)
    await db.commit()
