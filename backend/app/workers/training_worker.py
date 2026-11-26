"""Background training worker for personalized gesture models."""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from sqlalchemy import select

from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models import (
    Gesture,
    GestureRecording,
    ModelVersion,
    TrainingJob,
    TrainingStatus,
)
from app.ml.trainer import TrainingProgress, train_baseline_model, train_gru_model

settings = get_settings()


async def run_training_job(job_id: str, params: dict) -> None:
    """Execute a model training job in the background and persist results."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
        job = result.scalar_one_or_none()
        if job is None or job.status == TrainingStatus.cancelled:
            return

        job.status = TrainingStatus.running
        await db.commit()

        try:
            # Load gestures & recordings for the profile
            gestures_res = await db.execute(
                select(Gesture).where(
                    Gesture.profile_id == job.profile_id,
                    Gesture.enabled == True,
                )
            )
            gestures = gestures_res.scalars().all()

            recordings_by_gesture: Dict[str, List[str]] = {}
            for g in gestures:
                recs_res = await db.execute(
                    select(GestureRecording).where(
                        GestureRecording.gesture_id == g.id,
                        GestureRecording.is_neutral == False,
                    )
                )
                paths = [r.landmark_file_path for r in recs_res.scalars().all()]
                if paths:
                    recordings_by_gesture[g.name] = paths

            # Include neutral recordings if present
            neutral_res = await db.execute(
                select(GestureRecording).where(
                    GestureRecording.profile_id == job.profile_id,
                    GestureRecording.is_neutral == True,
                )
            )
            neutral_paths = [r.landmark_file_path for r in neutral_res.scalars().all()]
            if neutral_paths:
                recordings_by_gesture["neutral"] = neutral_paths

            if len(recordings_by_gesture) < 2:
                raise ValueError(
                    "At least 2 gesture classes (or 1 gesture + neutral) with recordings are required."
                )

            version_str = f"v{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            arch = params.get("architecture", "gru")
            ext = "pt" if arch == "gru" else "pkl"
            ckpt_dir = settings.checkpoints_path / job.profile_id
            ckpt_dir.mkdir(parents=True, exist_ok=True)
            output_path = ckpt_dir / f"{version_str}_{arch}.{ext}"

            loop = asyncio.get_running_loop()

            def on_progress(p: TrainingProgress) -> None:
                async def _update():
                    async with AsyncSessionLocal() as udb:
                        res = await udb.execute(select(TrainingJob).where(TrainingJob.id == job_id))
                        j = res.scalar_one_or_none()
                        if j and j.status == TrainingStatus.running:
                            j.current_epoch = p.current_epoch
                            j.progress = p.progress_pct
                            j.training_loss = p.training_loss
                            j.val_loss = p.val_loss
                            j.val_accuracy = p.val_accuracy
                            j.f1_score = p.f1_score
                            await udb.commit()

                asyncio.run_coroutine_threadsafe(_update(), loop)

            def is_cancelled() -> bool:
                return False

            if arch == "gru":
                metrics = await asyncio.to_thread(
                    train_gru_model,
                    recordings_by_gesture=recordings_by_gesture,
                    output_path=output_path,
                    num_epochs=params.get("epochs", settings.ml_default_epochs),
                    batch_size=params.get("batch_size", settings.ml_batch_size),
                    learning_rate=params.get("learning_rate", settings.ml_learning_rate),
                    patience=settings.ml_early_stop_patience,
                    device_str=settings.ml_device,
                    progress_callback=on_progress,
                    cancel_check=is_cancelled,
                )
            else:
                metrics = await asyncio.to_thread(
                    train_baseline_model,
                    recordings_by_gesture=recordings_by_gesture,
                    output_path=output_path,
                    progress_callback=on_progress,
                )

            # Re-fetch job to check cancellation
            await db.refresh(job)
            if job.status == TrainingStatus.cancelled:
                return

            class_mapping = {str(i): name for i, name in enumerate(sorted(recordings_by_gesture.keys()))}
            prep_config = {
                "target_frames": 30,
                "architecture": arch,
            }

            model_version = ModelVersion(
                id=str(uuid.uuid4()),
                profile_id=job.profile_id,
                version=version_str,
                architecture=arch,
                checkpoint_path=str(output_path),
                preprocessing_config=json.dumps(prep_config),
                evaluation_metrics=json.dumps(metrics),
                class_mapping=json.dumps(class_mapping),
                dataset_version=version_str,
                is_active=False,
                num_classes=len(class_mapping),
            )
            db.add(model_version)

            job.status = TrainingStatus.completed
            job.progress = 100
            job.val_accuracy = metrics.get("val_accuracy") or metrics.get("train_accuracy")
            job.f1_score = metrics.get("val_f1_weighted")
            job.val_loss = metrics.get("val_loss")
            job.completed_at = datetime.utcnow()
            await db.commit()

        except Exception as exc:
            await db.rollback()
            res = await db.execute(select(TrainingJob).where(TrainingJob.id == job_id))
            j = res.scalar_one_or_none()
            if j:
                j.status = TrainingStatus.failed
                j.error_message = str(exc)
                j.completed_at = datetime.utcnow()
                await db.commit()
