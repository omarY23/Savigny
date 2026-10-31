from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from sqlalchemy import update

from .database import Base, SessionLocal, engine, migrate_schema
from .models import ComplianceRun, TenderDocument
from .routers import integrations, tenders

Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Base.metadata.create_all(bind=engine)
migrate_schema()

# Analyses run in-process; any still marked running did not survive the
# restart and can be retried from the UI.
with SessionLocal() as _db:
    _db.execute(
        update(TenderDocument)
        .where(TenderDocument.analysis_status.in_(["pending", "running"]))
        .values(analysis_status="failed", analysis_error="Interrupted by a server restart")
    )
    _db.execute(
        update(ComplianceRun)
        .where(ComplianceRun.status.in_(["pending", "running"]))
        .values(status="failed", error="Interrupted by a server restart")
    )
    _db.commit()

app = FastAPI(
    title="Tender Workspace API",
    version="0.1.0",
    description="Person 2 product layer with a stable contract for Person 1 intelligence results.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(tenders.router, prefix="/api")
app.include_router(integrations.router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
