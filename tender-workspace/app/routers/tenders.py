from __future__ import annotations

import csv
import io
import shutil
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..analysis import is_analysable, run_bid_analysis, run_tender_analysis, start_bid_analysis
from ..models import BidDocument, Issue, Requirement, RequiredDocument, Tender, TenderDocument
from ..schemas import IssueCreate, IssueUpdate, RequiredDocumentUpdate, RequirementUpdate, TenderCreate
from ..services import get_tender_or_none, load_workspace, record_compliance_run, serialize, reset_extracted_data
from ..reports import write_workspace_report

router = APIRouter(prefix="/tenders", tags=["tenders"])


@router.get("")
def list_tenders(db: Session = Depends(get_db)) -> list[dict]:
    tenders = db.scalars(select(Tender).order_by(Tender.created_at.desc())).all()
    return [serialize(tender) for tender in tenders]


@router.post("")
def create_tender(payload: TenderCreate, db: Session = Depends(get_db)) -> dict:
    tender = Tender(**payload.model_dump())
    db.add(tender)
    db.commit()
    db.refresh(tender)
    return serialize(tender)


@router.get("/{tender_id}/workspace")
def get_workspace(tender_id: int, db: Session = Depends(get_db)) -> dict:
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    return workspace


@router.patch("/{tender_id}/requirements/{requirement_id}")
def update_requirement(
    tender_id: int,
    requirement_id: int,
    payload: RequirementUpdate,
    db: Session = Depends(get_db),
) -> dict:
    requirement = db.get(Requirement, requirement_id)
    if requirement is None or requirement.tender_id != tender_id:
        raise HTTPException(status_code=404, detail="Requirement not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(requirement, key, value)
    db.commit()
    db.refresh(requirement)
    return serialize(requirement)


@router.get("/{tender_id}/report.md")
def download_analysis_report(tender_id: int, db: Session = Depends(get_db)) -> Response:
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    _, content = write_workspace_report(workspace, event="manual-export")
    return Response(content, media_type="text/markdown; charset=utf-8",
                    headers=_attachment(f"tender-{tender_id}-analysis.md"))


@router.post("/{tender_id}/reset-analysis")
def reset_analysis(tender_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        return reset_extracted_data(db, tender_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{tender_id}/required-documents/{document_id}")
def update_required_document(
    tender_id: int,
    document_id: int,
    payload: RequiredDocumentUpdate,
    db: Session = Depends(get_db),
) -> dict:
    document = db.get(RequiredDocument, document_id)
    if document is None or document.tender_id != tender_id:
        raise HTTPException(status_code=404, detail="Required document not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(document, key, value)
    db.commit()
    db.refresh(document)
    return serialize(document)


@router.post("/{tender_id}/bid-documents")
def upload_bid_document(
    tender_id: int,
    background: BackgroundTasks,
    document_type: str = Form("Unclassified"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    if get_tender_or_none(db, tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    safe_name, target_path = _store_upload(tender_id, "bid", file)
    document = BidDocument(
        tender_id=tender_id,
        filename=safe_name,
        stored_path=str(target_path),
        document_type=document_type,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    # PDF bids are checked against every tender requirement right away.
    if is_analysable(safe_name):
        background.add_task(run_bid_analysis, start_bid_analysis(tender_id))
    return serialize(document)


@router.post("/{tender_id}/bid-analysis", status_code=202)
def rerun_bid_analysis(tender_id: int, background: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    """Check all requirements against all bid PDFs again."""
    if get_tender_or_none(db, tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    run_id = start_bid_analysis(tender_id)
    background.add_task(run_bid_analysis, run_id)
    return {"run_id": run_id}


def _store_upload(tender_id: int, kind: str, file: UploadFile) -> tuple[str, Path]:
    """Save an upload under uploads/<tender>/<kind>/ with a sanitised name."""
    safe_name = Path(file.filename or "document.bin").name
    target_dir = Path(settings.upload_dir) / str(tender_id) / kind
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    with target_path.open("wb") as output:
        shutil.copyfileobj(file.file, output)
    return safe_name, target_path


@router.post("/{tender_id}/tender-documents", status_code=202)
def upload_tender_document(
    tender_id: int,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Store a tender PDF and extract requirements, deadlines and forms from it."""
    if get_tender_or_none(db, tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=415, detail="Tender documents must be PDF files")
    safe_name, target_path = _store_upload(tender_id, "tender", file)
    document = TenderDocument(tender_id=tender_id, filename=safe_name, stored_path=str(target_path))
    db.add(document)
    db.commit()
    db.refresh(document)
    background.add_task(run_tender_analysis, document.id)
    return serialize(document)


@router.post("/{tender_id}/tender-documents/{document_id}/analyze", status_code=202)
def reanalyze_tender_document(
    tender_id: int,
    document_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
) -> dict:
    """Run the analysis again, e.g. after the engine was unavailable."""
    document = db.get(TenderDocument, document_id)
    if document is None or document.tender_id != tender_id:
        raise HTTPException(status_code=404, detail="Tender document not found")
    if document.analysis_status in {"pending", "running"}:
        raise HTTPException(status_code=409, detail="Analysis is already running")
    document.analysis_status = "pending"
    db.commit()
    background.add_task(run_tender_analysis, document.id)
    return serialize(document)


@router.post("/{tender_id}/issues")
def create_issue(tender_id: int, payload: IssueCreate, db: Session = Depends(get_db)) -> dict:
    if get_tender_or_none(db, tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    if payload.requirement_id is not None:
        requirement = db.get(Requirement, payload.requirement_id)
        if requirement is None or requirement.tender_id != tender_id:
            raise HTTPException(status_code=400, detail="Requirement does not belong to tender")
    issue = Issue(tender_id=tender_id, **payload.model_dump())
    db.add(issue)
    db.commit()
    db.refresh(issue)
    return serialize(issue)


@router.patch("/{tender_id}/issues/{issue_id}")
def update_issue(tender_id: int, issue_id: int, payload: IssueUpdate, db: Session = Depends(get_db)) -> dict:
    issue = db.get(Issue, issue_id)
    if issue is None or issue.tender_id != tender_id:
        raise HTTPException(status_code=404, detail="Issue not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(issue, key, value)
    db.commit()
    db.refresh(issue)
    return serialize(issue)


@router.post("/{tender_id}/submission-check")
def run_submission_check(tender_id: int, db: Session = Depends(get_db)) -> dict:
    try:
        run = record_compliance_run(db, tender_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    workspace = load_workspace(db, tender_id)
    return {"run": serialize(run), "submission": workspace["submission"]}


MATRIX_HEADERS = [
    "Requirement ID",
    "Tender section",
    "Requirement",
    "Mandatory",
    "Responsible person",
    "Evidence document",
    "Evidence page",
    "Status",
    "Comment",
]


def _matrix_rows(db: Session, tender_id: int) -> list[list]:
    """Compliance-matrix rows shared by the CSV and Excel exports."""
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    return [
        [
            item["external_id"],
            item["source_section"],
            item["text"],
            "Yes" if item["mandatory"] else "No",
            item["owner"],
            item["evidence_document"],
            item["evidence_page"] or "",
            item["check_status"],
            item["comment"],
        ]
        for item in workspace["requirements"]
    ]


def _attachment(filename: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{filename}"'}


@router.get("/{tender_id}/export.csv")
def export_compliance_matrix(tender_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    rows = _matrix_rows(db, tender_id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(MATRIX_HEADERS)
    writer.writerows(rows)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers=_attachment(f"tender-{tender_id}-compliance-matrix.csv"),
    )


@router.get("/{tender_id}/export.xlsx")
def export_compliance_workbook(tender_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    rows = _matrix_rows(db, tender_id)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Compliance Matrix"
    sheet.append(MATRIX_HEADERS)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E5947")
    for row in rows:
        sheet.append(row)
    widths = [18, 18, 70, 13, 22, 28, 14, 14, 40]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width
    sheet.freeze_panes = "A2"
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=_attachment(f"tender-{tender_id}-compliance-matrix.xlsx"),
    )
