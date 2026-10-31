from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    BidDocument,
    ExtractedField,
    Tender,
)
from ..schemas import CompliancePayload, ExtractionPayload, FieldExtractionPayload
from ..services import apply_compliance, apply_extraction, capture_workspace_report

router = APIRouter(prefix="/integrations/person1", tags=["person-1-integration"])


@router.post("/extraction")
def ingest_extraction(payload: ExtractionPayload, db: Session = Depends(get_db)) -> dict:
    if db.get(Tender, payload.tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    return apply_extraction(db, payload)


@router.post("/compliance")
def ingest_compliance(payload: CompliancePayload, db: Session = Depends(get_db)) -> dict:
    return apply_compliance(db, payload)


@router.post("/fields")
def ingest_fields(payload: FieldExtractionPayload, db: Session = Depends(get_db)) -> dict:
    """Person 1 posts structured fields extracted from bid documents.

    These feed the cross-document consistency checks (e.g. employee count, company
    name, turnover compared across multiple bid documents).
    """
    if db.get(Tender, payload.tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    bid_documents = {
        item.filename: item
        for item in db.scalars(
            select(BidDocument).where(BidDocument.tender_id == payload.tender_id)
        ).all()
    }
    created = 0
    unknown: list[str] = []
    for field in payload.fields:
        document = bid_documents.get(field.bid_document_filename)
        if document is None:
            unknown.append(field.bid_document_filename)
            continue
        db.add(
            ExtractedField(
                bid_document_id=document.id,
                field_name=field.field_name,
                field_value=field.field_value,
                value_type=field.value_type,
                page=field.page,
                confidence=field.confidence,
                source_quote=field.source_quote,
            )
        )
        created += 1
    db.commit()
    capture_workspace_report(db, payload.tender_id, event="field-extraction")
    return {
        "tender_id": payload.tender_id,
        "fields_created": created,
        "unknown_documents": sorted(set(unknown)),
    }
