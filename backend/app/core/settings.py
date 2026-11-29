import os
from pathlib import Path
from typing import List, Optional, Tuple
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "PillVision API"
    APP_VERSION: str = "3.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Security
    JWT_SECRET_KEY: str = "pillvision-dev-secret-key-replace-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # Database & Redis (PostgreSQL + pgvector in Docker/prod; SQLite default for local dev)
    DATABASE_URL: str = "sqlite:///./backend/pillvision.db"
    REDIS_URL: str = "redis://localhost:6379/0"

    # External AI & Speech Providers (server-side only, never exposed to frontend)
    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    SERPAPI_API_KEY: str = ""
    SARVAM_API_KEY: str = ""
    BHASHINI_API_KEY: str = ""
    BHASHINI_USER_ID: str = ""

    # Storage & Limits
    UPLOAD_DIR: str = "./backend/uploads"
    MAX_UPLOAD_BYTES: int = 10 * 1024 * 1024  # 10 MB
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]


_SETTINGS_CACHE: Optional[Tuple[Tuple[float, ...], Settings]] = None


def _env_mtimes() -> Tuple[float, ...]:
    candidates = (Path(".env"), Path("backend/.env"), Path("../.env"))
    return tuple(p.stat().st_mtime if p.exists() else 0.0 for p in candidates)


def get_settings() -> Settings:
    global _SETTINGS_CACHE
    mtimes = _env_mtimes()
    if _SETTINGS_CACHE is None or _SETTINGS_CACHE[0] != mtimes:
        settings = Settings()
        settings.GROQ_API_KEY = (settings.GROQ_API_KEY or "").strip().strip('"').strip("'")
        settings.GEMINI_API_KEY = (settings.GEMINI_API_KEY or "").strip().strip('"').strip("'")
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        _SETTINGS_CACHE = (mtimes, settings)
    return _SETTINGS_CACHE[1]
