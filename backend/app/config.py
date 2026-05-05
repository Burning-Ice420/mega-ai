from __future__ import annotations

import os
from functools import lru_cache


class Settings:
    def __init__(self) -> None:
        self.DATABASE_URL: str = os.getenv(
            "DATABASE_URL",
            "postgresql+asyncpg://faceframe:faceframe_secret@db:5432/faceframe",
        )
        self.CORS_ORIGINS: list[str] = os.getenv(
            "CORS_ORIGINS", "http://localhost:3000"
        ).split(",")
        self.MAX_FRAME_SIZE: int = int(os.getenv("MAX_FRAME_SIZE", str(2 * 1024 * 1024)))
        self.ENV: str = os.getenv("ENV", "production")
        self.DOCS_URL: str | None = "/docs" if self.ENV == "development" else None


@lru_cache()
def get_settings() -> Settings:
    return Settings()
