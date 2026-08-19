from __future__ import annotations

import csv
import io
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import BidDocument, Issue, Requirement, RequiredDocument, Tender
from ..schemas import IssueCreate, IssueUpdate, RequiredDocumentUpdate, RequirementUpdate, TenderCreate
from ..services import get_tender_or_none, load_workspace, record_compliance_run, serialize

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
    document_type: str = Form("Unclassified"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    if get_tender_or_none(db, tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    safe_name = Path(file.filename or "document.bin").name
    target_dir = Path(settings.upload_dir) / str(tender_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / safe_name
    with target_path.open("wb") as output:
        shutil.copyfileobj(file.file, output)
    document = BidDocument(
        tender_id=tender_id,
        filename=safe_name,
        stored_path=str(target_path),
        document_type=document_type,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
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


@router.get("/{tender_id}/export.csv")
def export_compliance_matrix(tender_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Tender not found")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "Requirement ID",
        "Tender section",
        "Requirement",
        "Mandatory",
        "Responsible person",
        "Evidence document",
        "Evidence page",
        "Status",
        "Comment",
    ])
    for item in workspace["requirements"]:
        writer.writerow([
            item["external_id"],
            item["source_section"],
            item["text"],
            "Yes" if item["mandatory"] else "No",
            item["owner"],
            item["evidence_document"],
            item["evidence_page"] or "",
            item["check_status"],
            item["comment"],
        ])
    filename = f"tender-{tender_id}-compliance-matrix.csv"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return StreamingResponse(iter([buffer.getvalue()]), media_type="text/csv", headers=headers)


@router.get("/{tender_id}/export.xlsx")
def export_compliance_workbook(tender_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Compliance Matrix"
    headers = [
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
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1E5947")
    for item in workspace["requirements"]:
        sheet.append([
            item["external_id"],
            item["source_section"],
            item["text"],
            "Yes" if item["mandatory"] else "No",
            item["owner"],
            item["evidence_document"],
            item["evidence_page"] or "",
            item["check_status"],
            item["comment"],
        ])
    widths = [18, 18, 70, 13, 22, 28, 14, 14, 40]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + index)].width = width
    sheet.freeze_panes = "A2"
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    filename = f"tender-{tender_id}-compliance-matrix.xlsx"
    response_headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return StreamingResponse(output, media_type=media_type, headers=response_headers)
