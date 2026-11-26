"""SQLAlchemy ORM models."""
from __future__ import annotations

import enum
import json
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.utcnow()


class UserRole(str, enum.Enum):
    patient = "patient"
    caregiver = "caregiver"
    admin = "admin"


class GestureType(str, enum.Enum):
    static = "static"
    dynamic = "dynamic"


class TrainingStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class RecognitionStatus(str, enum.Enum):
    confirmed = "confirmed"
    rejected = "rejected"
    manual = "manual"
    cancelled = "cancelled"


class UserFeedback(str, enum.Enum):
    correct = "correct"
    incorrect = "incorrect"
    unintended = "unintended"


class PermissionLevel(str, enum.Enum):
    read = "read"
    write = "write"
    admin = "admin"


class PermissionStatus(str, enum.Enum):
    pending = "pending"
    active = "active"
    revoked = "revoked"


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------

class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.patient, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    owned_profiles: Mapped[list[CommunicationProfile]] = relationship(
        "CommunicationProfile", back_populates="owner", foreign_keys="CommunicationProfile.owner_user_id"
    )
    caregiver_permissions: Mapped[list[CaregiverPermission]] = relationship(
        "CaregiverPermission", back_populates="caregiver", foreign_keys="CaregiverPermission.caregiver_id"
    )


# ---------------------------------------------------------------------------
# Communication Profile
# ---------------------------------------------------------------------------

class CommunicationProfile(Base):
    __tablename__ = "communication_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    preferred_hand: Mapped[str] = mapped_column(String(10), default="right", nullable=False)
    accessibility_settings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    owner: Mapped[User] = relationship("User", back_populates="owned_profiles")
    gestures: Mapped[list[Gesture]] = relationship("Gesture", back_populates="profile", cascade="all, delete-orphan")
    training_jobs: Mapped[list[TrainingJob]] = relationship("TrainingJob", back_populates="profile", cascade="all, delete-orphan")
    model_versions: Mapped[list[ModelVersion]] = relationship("ModelVersion", back_populates="profile", cascade="all, delete-orphan")
    communication_events: Mapped[list[CommunicationEvent]] = relationship("CommunicationEvent", back_populates="profile", cascade="all, delete-orphan")
    recognition_settings: Mapped[Optional[RecognitionSettings]] = relationship("RecognitionSettings", back_populates="profile", uselist=False, cascade="all, delete-orphan")
    caregiver_permissions: Mapped[list[CaregiverPermission]] = relationship("CaregiverPermission", back_populates="profile", cascade="all, delete-orphan")

    def get_accessibility_settings(self) -> dict:
        if self.accessibility_settings:
            return json.loads(self.accessibility_settings)
        return {}

    def set_accessibility_settings(self, settings: dict) -> None:
        self.accessibility_settings = json.dumps(settings)


# ---------------------------------------------------------------------------
# Caregiver Permissions
# ---------------------------------------------------------------------------

class CaregiverPermission(Base):
    __tablename__ = "caregiver_permissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    caregiver_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    permission_level: Mapped[PermissionLevel] = mapped_column(Enum(PermissionLevel), default=PermissionLevel.write)
    status: Mapped[PermissionStatus] = mapped_column(Enum(PermissionStatus), default=PermissionStatus.active)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    caregiver: Mapped[User] = relationship("User", back_populates="caregiver_permissions")
    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="caregiver_permissions")


# ---------------------------------------------------------------------------
# Gesture
# ---------------------------------------------------------------------------

class Gesture(Base):
    __tablename__ = "gestures"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phrase: Mapped[str] = mapped_column(String(1024), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    gesture_type: Mapped[GestureType] = mapped_column(Enum(GestureType), default=GestureType.static)
    category: Mapped[str] = mapped_column(String(100), default="general", nullable=False)
    preferred_hand: Mapped[str] = mapped_column(String(10), default="right", nullable=False)
    requires_confirmation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="gestures")
    recordings: Mapped[list[GestureRecording]] = relationship("GestureRecording", back_populates="gesture", cascade="all, delete-orphan")
    communication_events: Mapped[list[CommunicationEvent]] = relationship("CommunicationEvent", back_populates="gesture")


# ---------------------------------------------------------------------------
# Gesture Recording
# ---------------------------------------------------------------------------

class GestureRecording(Base):
    __tablename__ = "gesture_recordings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    gesture_id: Mapped[str] = mapped_column(ForeignKey("gestures.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    session_id: Mapped[str] = mapped_column(String(36), nullable=False)
    landmark_file_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    frame_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    tracking_quality: Mapped[float] = mapped_column(Float, default=1.0)
    handedness: Mapped[str] = mapped_column(String(10), default="right", nullable=False)
    is_neutral: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    gesture: Mapped[Gesture] = relationship("Gesture", back_populates="recordings")


# ---------------------------------------------------------------------------
# Training Job
# ---------------------------------------------------------------------------

class TrainingJob(Base):
    __tablename__ = "training_jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[TrainingStatus] = mapped_column(Enum(TrainingStatus), default=TrainingStatus.pending)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_epoch: Mapped[int] = mapped_column(Integer, default=0)
    total_epochs: Mapped[int] = mapped_column(Integer, default=50)
    training_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    val_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    val_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    f1_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    architecture: Mapped[str] = mapped_column(String(50), default="gru")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="training_jobs")


# ---------------------------------------------------------------------------
# Model Version
# ---------------------------------------------------------------------------

class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    architecture: Mapped[str] = mapped_column(String(50), nullable=False)
    checkpoint_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    preprocessing_config: Mapped[str] = mapped_column(Text, nullable=False)  # JSON
    evaluation_metrics: Mapped[str] = mapped_column(Text, nullable=False)   # JSON
    class_mapping: Mapped[str] = mapped_column(Text, nullable=False)         # JSON
    dataset_version: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
    num_classes: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="model_versions")
    communication_events: Mapped[list[CommunicationEvent]] = relationship("CommunicationEvent", back_populates="model_version")

    def get_preprocessing_config(self) -> dict:
        return json.loads(self.preprocessing_config)

    def get_evaluation_metrics(self) -> dict:
        return json.loads(self.evaluation_metrics)

    def get_class_mapping(self) -> dict:
        return json.loads(self.class_mapping)


# ---------------------------------------------------------------------------
# Communication Event
# ---------------------------------------------------------------------------

class CommunicationEvent(Base):
    __tablename__ = "communication_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False)
    gesture_id: Mapped[Optional[str]] = mapped_column(ForeignKey("gestures.id", ondelete="SET NULL"), nullable=True)
    model_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True)
    spoken_phrase: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    inference_latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    recognition_status: Mapped[RecognitionStatus] = mapped_column(Enum(RecognitionStatus), nullable=False)
    user_feedback: Mapped[Optional[UserFeedback]] = mapped_column(Enum(UserFeedback), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="communication_events")
    gesture: Mapped[Optional[Gesture]] = relationship("Gesture", back_populates="communication_events")
    model_version: Mapped[Optional[ModelVersion]] = relationship("ModelVersion", back_populates="communication_events")


# ---------------------------------------------------------------------------
# Recognition Settings
# ---------------------------------------------------------------------------

class RecognitionSettings(Base):
    __tablename__ = "recognition_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("communication_profiles.id", ondelete="CASCADE"), nullable=False, unique=True)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.85)
    probability_margin: Mapped[float] = mapped_column(Float, default=0.15)
    stability_duration_ms: Mapped[int] = mapped_column(Integer, default=500)
    cooldown_ms: Mapped[int] = mapped_column(Integer, default=2000)
    smoothing_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    smoothing_alpha: Mapped[float] = mapped_column(Float, default=0.7)
    confirmation_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    auto_speak: Mapped[bool] = mapped_column(Boolean, default=True)
    voice_rate: Mapped[float] = mapped_column(Float, default=1.0)
    voice_volume: Mapped[float] = mapped_column(Float, default=1.0)
    voice_pitch: Mapped[float] = mapped_column(Float, default=1.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    profile: Mapped[CommunicationProfile] = relationship("CommunicationProfile", back_populates="recognition_settings")
