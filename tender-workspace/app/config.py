import os
from pathlib import Path
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./tender_workspace.db")
    upload_dir: str = os.getenv("UPLOAD_DIR", "./uploads")
    analysis_report_dir: str = os.getenv(
        "ANALYSIS_REPORT_DIR", str(Path(__file__).resolve().parents[1] / "reports")
    )
    # Person 1 analysis engine (backend/), which extracts tender data.
    analysis_url: str = os.getenv("ANALYSIS_URL", "http://localhost:8001")
    analysis_poll_seconds: float = float(os.getenv("ANALYSIS_POLL_SECONDS", "3"))
    cors_origins: tuple[str, ...] = tuple(
        value.strip()
        for value in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
        if value.strip()
    )


settings = Settings()
