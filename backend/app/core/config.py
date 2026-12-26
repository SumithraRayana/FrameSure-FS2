"""Application settings, read from environment variables (see .env.example)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> parents[3] is the repository root.
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://framesure:framesure@localhost:5432/framesure"
    # Uploaded videos and extracted frames live here (a Docker volume in Compose).
    data_dir: Path = REPO_ROOT / "data"
    # Committed test clips, demo clip and demo annotations.
    sample_data_dir: Path = REPO_ROOT / "sample_data"

    # Upload limits. The task says clips under a minute are fine; these caps
    # keep an 8 GB laptop safe if someone uploads a feature film by mistake.
    max_upload_mb: int = 200
    max_video_seconds: float = 180.0
    max_frames: int = 6000

    jpeg_quality: int = 2              # ffmpeg -q:v, 2 = visually lossless, 31 = worst
    ffmpeg_timeout_seconds: int = 600
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    seed_demo_data: bool = True

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
