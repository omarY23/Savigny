from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    BidDocument,
    CheckEvidence,
    ExtractedField,
    Requirement,
    RequirementCheck,
    RequirementCondition,
    RequirementSource,
    RequiredDocument,
    Tender,
    TenderDeadline,
    TenderForm,
)
from ..schemas import CompliancePayload, ExtractionPayload, FieldExtractionPayload

router = APIRouter(prefix="/integrations/person1", tags=["person-1-integration"])


@router.post("/extraction")
def ingest_extraction(payload: ExtractionPayload, db: Session = Depends(get_db)) -> dict:
    if db.get(Tender, payload.tender_id) is None:
        raise HTTPException(status_code=404, detail="Tender not found")

    existing_requirements = db.scalars(
        select(Requirement).where(Requirement.tender_id == payload.tender_id)
    ).all()
    existing_by_external_id = {item.external_id: item for item in existing_requirements}

    for incoming in payload.requirements:
        data = incoming.model_dump(exclude={"conditions", "sources"})
        requirement = existing_by_external_id.get(incoming.external_id)
        if requirement is None:
            requirement = Requirement(tender_id=payload.tender_id, **data)
            db.add(requirement)
            db.flush()
        else:
            for key, value in data.items():
                setattr(requirement, key, value)
            db.execute(delete(RequirementCondition).where(RequirementCondition.requirement_id == requirement.id))
            db.execute(delete(RequirementSource).where(RequirementSource.requirement_id == requirement.id))
        for condition in incoming.conditions:
            db.add(RequirementCondition(requirement_id=requirement.id, **condition.model_dump()))
        for source in incoming.sources:
            db.add(RequirementSource(requirement_id=requirement.id, **source.model_dump()))

    known_documents = {
        item.name: item
        for item in db.scalars(
            select(RequiredDocument).where(RequiredDocument.tender_id == payload.tender_id)
        ).all()
    }
    for incoming in payload.required_documents:
        document = known_documents.get(incoming.name)
        if document is None:
            db.add(RequiredDocument(tender_id=payload.tender_id, **incoming.model_dump()))
        else:
            document.source_section = incoming.source_section
            document.mandatory = incoming.mandatory

    db.execute(delete(TenderDeadline).where(TenderDeadline.tender_id == payload.tender_id))
    for incoming in payload.deadlines:
        db.add(TenderDeadline(tender_id=payload.tender_id, **incoming.model_dump()))

    db.execute(delete(TenderForm).where(TenderForm.tender_id == payload.tender_id))
    for incoming in payload.forms:
        db.add(TenderForm(tender_id=payload.tender_id, **incoming.model_dump()))

    db.commit()
    return {
        "tender_id": payload.tender_id,
        "requirements_received": len(payload.requirements),
        "required_documents_received": len(payload.required_documents),
        "deadlines_received": len(payload.deadlines),
        "forms_received": len(payload.forms),
    }


@router.post("/compliance")
def ingest_compliance(payload: CompliancePayload, db: Session = Depends(get_db)) -> dict:
    requirements = db.scalars(
        select(Requirement).where(Requirement.tender_id == payload.tender_id)
    ).all()
    by_external_id = {item.external_id: item for item in requirements}
    missing_ids: list[str] = []
    updated = 0
    for result in payload.results:
        requirement = by_external_id.get(result.requirement_external_id)
        if requirement is None:
            missing_ids.append(result.requirement_external_id)
            continue
        requirement.check_status = result.status
        requirement.check_reason = result.reason
        requirement.evidence_document = result.evidence_document
        requirement.evidence_page = result.evidence_page
        db.execute(delete(RequirementCheck).where(RequirementCheck.requirement_id == requirement.id))
        for check in result.checks:
            evidence_items = check.evidence
            check_data = check.model_dump(exclude={"evidence"})
            new_check = RequirementCheck(requirement_id=requirement.id, **check_data)
            db.add(new_check)
            db.flush()
            for evidence in evidence_items:
                db.add(CheckEvidence(requirement_check_id=new_check.id, **evidence.model_dump()))
        updated += 1
    db.commit()
    return {"tender_id": payload.tender_id, "updated": updated, "unknown_requirement_ids": missing_ids}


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
    return {
        "tender_id": payload.tender_id,
        "fields_created": created,
        "unknown_documents": sorted(set(unknown)),
    }
