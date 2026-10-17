# app/api/routes/analysis.py

import json
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, UploadFile

from app.api import jobs
from app.api.routes.dependencies import (
    get_bid_assessor,
    get_document_parser,
    get_structural_chunker,
    get_tender_analyzer,
)
from app.product.compliance.assessor import TenderRequirement
from app.product.contract import build_extraction_payload

router = APIRouter(tags=["analysis"])

MAX_UPLOAD_BYTES = 50 * 1024 * 1024


async def _read_pdf(file: UploadFile) -> tuple[str, bytes]:
    filename = Path(file.filename or "document.pdf").name

    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail=f"Only PDF documents are supported: {filename}")

    content = await file.read()

    if not content:
        raise HTTPException(status_code=400, detail=f"Empty file: {filename}")

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"File too large: {filename}")

    return filename, content


@router.post("/analyze", status_code=202)
async def start_tender_analysis(file: UploadFile) -> dict:
    """Extract requirements, deadlines and forms from a tender PDF."""

    def work(paths, progress):
        document = get_document_parser().parse(paths[0])
        analysis = get_tender_analyzer().analyze(document, on_progress=progress)
        return build_extraction_payload(analysis, document_name=paths[0].name)

    return jobs.submit([await _read_pdf(file)], work).public()


@router.post("/compliance", status_code=202)
async def start_bid_compliance(
    files: list[UploadFile],
    requirements: str = Form(..., description='JSON list of {"external_id", "text"}'),
) -> dict:
    """Check tender requirements against bid PDFs."""

    try:
        items = [TenderRequirement(str(item["external_id"]), str(item["text"])) for item in json.loads(requirements)]
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid requirements: {exc}") from exc

    if not items:
        raise HTTPException(status_code=422, detail="No requirements to check")

    uploads = [await _read_pdf(file) for file in files]

    def work(paths, progress):
        chunks, names = [], {}
        for path in paths:
            document = get_document_parser().parse(path)
            names[document.id] = path.name
            chunks.extend(get_structural_chunker().chunk(document))
        return {"results": get_bid_assessor().assess(items, chunks, names, on_progress=progress)}

    return jobs.submit(uploads, work).public()


@router.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    job = jobs.get(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Unknown analysis job")

    return job.public()
