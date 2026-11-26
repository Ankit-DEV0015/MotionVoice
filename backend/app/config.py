"""Application configuration using pydantic-settings."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_env: str = "development"
    app_secret_key: str = "dev-secret-key-change-in-production"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_reload: bool = True
    debug_recognition: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str = "sqlite+aiosqlite:///./motionvoice.db"

    # JWT
    jwt_secret_key: str = "dev-jwt-secret-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 hours

    # CORS
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    # Storage
    storage_root: str = "../storage"
    datasets_dir: str = "../storage/datasets"
    checkpoints_dir: str = "../storage/checkpoints"

    @property
    def datasets_path(self) -> Path:
        p = Path(self.datasets_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def checkpoints_path(self) -> Path:
        p = Path(self.checkpoints_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    # Rate Limiting
    rate_limit_auth: str = "10/minute"
    rate_limit_api: str = "100/minute"

    # WebSocket
    ws_max_frame_queue: int = 5
    ws_capture_fps: int = 15

    # ML
    ml_device: str = "cpu"
    ml_default_epochs: int = 50
    ml_early_stop_patience: int = 10
    ml_batch_size: int = 32
    ml_learning_rate: float = 0.001

    # Recognition Defaults
    default_confidence_threshold: float = 0.85
    default_probability_margin: float = 0.15
    default_stability_duration_ms: int = 500
    default_cooldown_ms: int = 2000


@lru_cache()
def get_settings() -> Settings:
    return Settings()
