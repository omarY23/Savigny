"""Runs analyses through the Person 1 engine (backend/).

The engine exposes asynchronous jobs: POST /analyze (tender PDF) or
POST /compliance (requirements + bid PDFs) start a job, GET /jobs/{id}
reports progress and finally the result. This module drives one job,
mirrors its progress onto a workspace row, and stores the result with the
same code paths as the integration endpoints.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path

import httpx
from sqlalchemy import select

from .config import settings
from .database import SessionLocal
from .models import BidDocument, ComplianceRun, Requirement, TenderDocument
from .schemas import CompliancePayload, ExtractionPayload
from .services import apply_compliance, apply_extraction, load_workspace, capture_workspace_report

# A local model on CPU needs minutes to hours; stop waiting after six hours.
MAX_WAIT_SECONDS = 6 * 3600


def _update(model, row_id: int, **fields) -> None:
    with SessionLocal() as db:
        row = db.get(model, row_id)
        if row is None:
            return
        for key, value in fields.items():
            setattr(row, key, value)
        db.commit()


def _run_engine_job(
    endpoint: str,
    files: list[Path],
    data: dict | None,
    on_progress: Callable[[int, int], None],
    on_detail: Callable[[dict], None] | None = None,
) -> dict:
    """Upload files to an engine endpoint and wait for the job result."""

    with httpx.Client(base_url=settings.analysis_url, timeout=60) as client, ExitStack() as stack:
        uploads = [
            ("files" if endpoint == "/compliance" else "file", (path.name, stack.enter_context(path.open("rb")), "application/pdf"))
            for path in files
        ]
        response = client.post(endpoint, files=uploads, data=data)
        response.raise_for_status()
        job_id = response.json()["id"]

        deadline = time.monotonic() + MAX_WAIT_SECONDS
        while True:
            job = client.get(f"/jobs/{job_id}").raise_for_status().json()
            on_progress(job["done"], job["total"])
            if on_detail is not None:
                on_detail(job.get("detail", {}))

            if job["status"] == "done":
                return job["result"]
            if job["status"] == "failed":
                raise RuntimeError(job["error"] or "Analysis failed")
            if time.monotonic() > deadline:
                raise TimeoutError("Analysis did not finish in time")

            time.sleep(settings.analysis_poll_seconds)


def _error_message(exc: Exception) -> str:
    if isinstance(exc, httpx.ConnectError):
        return f"Analysis engine not reachable at {settings.analysis_url}"
    return f"{type(exc).__name__}: {exc}"


def run_tender_analysis(document_id: int) -> None:
    """Background task: extract requirements, deadlines and forms."""

    with SessionLocal() as db:
        document = db.get(TenderDocument, document_id)
        if document is None:
            return
        tender_id, path = document.tender_id, Path(document.stored_path)

    _update(TenderDocument, document_id, analysis_status="running", analysis_detail={}, analysis_error="", analysis_done=0, analysis_total=0)

    try:
        result = _run_engine_job(
            "/analyze",
            [path],
            None,
            lambda done, total: _update(TenderDocument, document_id, analysis_done=done, analysis_total=total),
            lambda detail: _update(TenderDocument, document_id, analysis_detail=detail),
        )
        with SessionLocal() as db:
            apply_extraction(db, ExtractionPayload.model_validate({**result, "tender_id": tender_id}))
        _update(TenderDocument, document_id, analysis_status="done", analysis_detail={}, analyzed_at=datetime.utcnow())
        with SessionLocal() as db:
            capture_workspace_report(db, tender_id, event="tender-analysis-completed")

    except Exception as exc:
        _update(TenderDocument, document_id, analysis_status="failed", analysis_detail={}, analysis_error=_error_message(exc))
        with SessionLocal() as db:
            capture_workspace_report(db, tender_id, event="tender-analysis-failed")


def is_analysable(filename: str) -> bool:
    return filename.lower().endswith(".pdf")


def start_bid_analysis(tender_id: int) -> int:
    """Create a bid-analysis run for the tender; returns its id."""

    with SessionLocal() as db:
        run = ComplianceRun(tender_id=tender_id, kind="bid_analysis", status="pending")
        db.add(run)
        db.commit()
        return run.id


def run_bid_analysis(run_id: int) -> None:
    """Background task: check all tender requirements against all bid PDFs."""

    with SessionLocal() as db:
        run = db.get(ComplianceRun, run_id)
        if run is None:
            return
        tender_id = run.tender_id
        requirements = [
            {"external_id": item.external_id, "text": item.text}
            for item in db.scalars(select(Requirement).where(Requirement.tender_id == tender_id))
        ]
        documents = [
            (item.id, Path(item.stored_path))
            for item in db.scalars(select(BidDocument).where(BidDocument.tender_id == tender_id))
            if is_analysable(item.filename)
        ]

    _update(ComplianceRun, run_id, status="running", analysis_detail={}, error="", progress_done=0, progress_total=0)

    try:
        if not requirements:
            raise ValueError("No tender requirements yet: analyse the tender documents first")
        if not documents:
            raise ValueError("No PDF bid documents to analyse")

        result = _run_engine_job(
            "/compliance",
            [path for _, path in documents],
            {"requirements": json.dumps(requirements, ensure_ascii=False)},
            lambda done, total: _update(ComplianceRun, run_id, progress_done=done, progress_total=total),
            lambda detail: _update(ComplianceRun, run_id, analysis_detail=detail),
        )

        with SessionLocal() as db:
            apply_compliance(db, CompliancePayload.model_validate({**result, "tender_id": tender_id}))
            for document_id, _ in documents:
                db.get(BidDocument, document_id).processing_status = "ANALYZED"
            db.commit()
            submission = load_workspace(db, tender_id)["submission"]

        _update(
            ComplianceRun,
            run_id,
            status="done",
            analysis_detail={},
            score=submission["readiness"],
            blocker_count=len(submission["blockers"]),
            warning_count=len(submission["warnings"]),
        )
        with SessionLocal() as db:
            capture_workspace_report(db, tender_id, event="bid-analysis-completed")

    except Exception as exc:
        _update(ComplianceRun, run_id, status="failed", analysis_detail={}, error=_error_message(exc))
        with SessionLocal() as db:
            capture_workspace_report(db, tender_id, event="bid-analysis-failed")
