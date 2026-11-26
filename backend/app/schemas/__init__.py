"""Pydantic schemas for all API requests and responses."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="patient", pattern="^(patient|caregiver)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    role: str
    full_name: str


class UserOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------

class ProfileCreate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=255)
    preferred_language: str = Field(default="en", max_length=10)
    preferred_hand: str = Field(default="right", pattern="^(left|right|both)$")
    accessibility_settings: Optional[Dict[str, Any]] = None


class ProfileUpdate(BaseModel):
    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
    preferred_language: Optional[str] = Field(None, max_length=10)
    preferred_hand: Optional[str] = Field(None, pattern="^(left|right|both)$")
    accessibility_settings: Optional[Dict[str, Any]] = None


class ProfileOut(BaseModel):
    id: str
    owner_user_id: str
    display_name: str
    preferred_language: str
    preferred_hand: str
    accessibility_settings: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    gesture_count: int = 0
    active_model_version: Optional[str] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Gestures
# ---------------------------------------------------------------------------

class GestureCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    phrase: str = Field(..., min_length=1, max_length=1024)
    description: Optional[str] = Field(None, max_length=2048)
    gesture_type: str = Field(default="static", pattern="^(static|dynamic)$")
    category: str = Field(default="general", max_length=100)
    preferred_hand: str = Field(default="right", pattern="^(left|right|both)$")
    requires_confirmation: bool = False


class GestureUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    phrase: Optional[str] = Field(None, min_length=1, max_length=1024)
    description: Optional[str] = Field(None, max_length=2048)
    gesture_type: Optional[str] = Field(None, pattern="^(static|dynamic)$")
    category: Optional[str] = Field(None, max_length=100)
    enabled: Optional[bool] = None
    requires_confirmation: Optional[bool] = None


class GestureOut(BaseModel):
    id: str
    profile_id: str
    name: str
    phrase: str
    description: Optional[str]
    gesture_type: str
    category: str
    preferred_hand: str
    requires_confirmation: bool
    enabled: bool
    recording_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Recordings
# ---------------------------------------------------------------------------

class RecordingUpload(BaseModel):
    session_id: str
    landmark_sequence: List[Dict[str, Any]]  # list of frame landmarks
    frame_timestamps: List[float]
    handedness: str = "right"
    is_neutral: bool = False
    duration_ms: int


class RecordingOut(BaseModel):
    id: str
    gesture_id: str
    profile_id: str
    session_id: str
    landmark_file_path: str
    frame_count: int
    duration_ms: int
    tracking_quality: float
    handedness: str
    is_neutral: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetQuality(BaseModel):
    total_recordings: int
    gesture_counts: Dict[str, int]
    neutral_count: int
    min_recordings_per_gesture: int
    max_recordings_per_gesture: int
    missing_landmark_ratio: float
    warnings: List[str]
    errors: List[str]
    is_sufficient: bool


# ---------------------------------------------------------------------------
# Training
# ---------------------------------------------------------------------------

class TrainingRequest(BaseModel):
    architecture: str = Field(default="gru", pattern="^(gru|random_forest)$")
    epochs: int = Field(default=50, ge=5, le=500)
    batch_size: int = Field(default=32, ge=4, le=256)
    learning_rate: float = Field(default=0.001, ge=0.0001, le=0.1)


class TrainingJobOut(BaseModel):
    id: str
    profile_id: str
    status: str
    progress: int
    current_epoch: int
    total_epochs: int
    training_loss: Optional[float]
    val_loss: Optional[float]
    val_accuracy: Optional[float]
    f1_score: Optional[float]
    error_message: Optional[str]
    architecture: str
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Model Versions
# ---------------------------------------------------------------------------

class ModelVersionOut(BaseModel):
    id: str
    profile_id: str
    version: str
    architecture: str
    evaluation_metrics: Dict[str, Any]
    class_mapping: Dict[str, str]
    dataset_version: str
    is_active: bool
    num_classes: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Communication
# ---------------------------------------------------------------------------

class CommunicationEventCreate(BaseModel):
    profile_id: str
    gesture_id: Optional[str] = None
    model_version_id: Optional[str] = None
    spoken_phrase: str
    confidence: Optional[float] = None
    inference_latency_ms: Optional[int] = None
    recognition_status: str = "confirmed"


class CommunicationEventOut(BaseModel):
    id: str
    profile_id: str
    gesture_id: Optional[str]
    model_version_id: Optional[str]
    spoken_phrase: str
    confidence: Optional[float]
    inference_latency_ms: Optional[int]
    recognition_status: str
    user_feedback: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class FeedbackUpdate(BaseModel):
    user_feedback: str = Field(..., pattern="^(correct|incorrect|unintended)$")
    landmark_sequence: Optional[List[Dict[str, Any]]] = None
    consent_to_retain: bool = False


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

class RecognitionSettingsOut(BaseModel):
    id: str
    profile_id: str
    confidence_threshold: float
    probability_margin: float
    stability_duration_ms: int
    cooldown_ms: int
    smoothing_enabled: bool
    smoothing_alpha: float
    confirmation_mode: bool
    auto_speak: bool
    voice_rate: float
    voice_volume: float
    voice_pitch: float

    model_config = {"from_attributes": True}


class RecognitionSettingsUpdate(BaseModel):
    confidence_threshold: Optional[float] = Field(None, ge=0.1, le=1.0)
    probability_margin: Optional[float] = Field(None, ge=0.0, le=1.0)
    stability_duration_ms: Optional[int] = Field(None, ge=100, le=5000)
    cooldown_ms: Optional[int] = Field(None, ge=500, le=10000)
    smoothing_enabled: Optional[bool] = None
    smoothing_alpha: Optional[float] = Field(None, ge=0.0, le=1.0)
    confirmation_mode: Optional[bool] = None
    auto_speak: Optional[bool] = None
    voice_rate: Optional[float] = Field(None, ge=0.1, le=3.0)
    voice_volume: Optional[float] = Field(None, ge=0.0, le=1.0)
    voice_pitch: Optional[float] = Field(None, ge=0.0, le=2.0)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

class AnalyticsOut(BaseModel):
    total_communications: int
    confirmed_communications: int
    rejected_attempts: int
    manual_communications: int
    avg_confidence: Optional[float]
    avg_latency_ms: Optional[float]
    p95_latency_ms: Optional[float]
    most_used_phrases: List[Dict[str, Any]]
    feedback_summary: Dict[str, int]
    daily_activity: List[Dict[str, Any]]


# ---------------------------------------------------------------------------
# WebSocket message types
# ---------------------------------------------------------------------------

class WSFrameMessage(BaseModel):
    type: str = "frame"
    frame_data: str  # base64 encoded JPEG
    frame_id: str
    timestamp: float
    profile_id: str
    model_version_id: Optional[str] = None


class WSRecognitionResult(BaseModel):
    type: str = "recognition"
    frame_id: str
    timestamp: float
    tracking_status: str
    hand_landmarks: Optional[List[Dict[str, Any]]] = None
    predicted_gesture: Optional[str] = None
    predicted_gesture_id: Optional[str] = None
    confidence: Optional[float] = None
    probability_margin: Optional[float] = None
    recognition_state: str = "IDLE"
    confirmed_phrase: Optional[str] = None
    event_id: Optional[str] = None
    model_version: Optional[str] = None
    inference_latency_ms: Optional[int] = None
    rejection_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardOut(BaseModel):
    profile: Optional[ProfileOut]
    gesture_count: int
    training_status: Optional[str]
    last_recognized_phrase: Optional[str]
    total_communications: int
    avg_latency_ms: Optional[float]
    camera_ready: bool
    active_model_version: Optional[str]
    active_model_id: Optional[str]
