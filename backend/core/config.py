"""
Environment-driven configuration for RESQGRID FastAPI backend.
Never commit production credentials or real secret keys.
"""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_SQLITE_PATH = BASE_DIR / "resqgrid.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "RESQGRID Disaster Response & Incident Command API"
    APP_VERSION: str = "3.0.0"
    ENVIRONMENT: str = "development"  # development | staging | production
    DEBUG: bool = True

    # Database: SQLite for local dev, PostgreSQL URL for production
    DATABASE_URL: str = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    # Security / Auth
    SECRET_KEY: str = "dev-only-change-this-secret-key-before-production-deployment-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # CORS (comma-separated origins in env, no wildcard when allow_credentials=True)
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # Seeding & Upload storage
    SEED_DEMO_DATA: bool = True
    UPLOAD_DIR: str = str((BASE_DIR / "uploads").as_posix())

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()

