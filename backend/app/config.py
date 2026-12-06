"""Application configuration loaded from backend/.env and environment variables."""

from pathlib import Path
from functools import lru_cache
import os
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


class Settings:
    """Central settings for TRUTHGRAPH backend."""

    def __init__(self) -> None:
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
        self.gemini_model: str = os.getenv("GEMINI_MODEL", "").strip()
        db_raw = os.getenv("DATABASE_PATH", str(BACKEND_DIR / "truthgraph.db"))
        db_path = Path(db_raw)
        if not db_path.is_absolute():
            db_path = (BACKEND_DIR / db_path).resolve()
        self.database_path: Path = db_path

        cors_raw = os.getenv(
            "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        )
        self.cors_origins: list[str] = [
            origin.strip() for origin in cors_raw.split(",") if origin.strip()
        ]
        self.max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
        self.max_upload_bytes: int = self.max_upload_size_mb * 1024 * 1024

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
