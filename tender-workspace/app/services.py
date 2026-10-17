from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from .schemas import CompliancePayload, ExtractionPayload
from .models import (
    BidDocument,
    CheckEvidence,
    CheckStatus,
    ComplianceRun,
    Issue,
    IssueStatus,
    Requirement,
    RequirementCheck,
    RequirementCondition,
    RequirementSource,
    RequiredDocument,
    Tender,
    TenderDeadline,
    TenderForm,
)


def get_tender_or_none(db: Session, tender_id: int) -> Tender | None:
    return db.get(Tender, tender_id)


def load_workspace(db: Session, tender_id: int) -> dict | None:
    tender = db.scalar(
        select(Tender)
        .where(Tender.id == tender_id)
        .options(
            selectinload(Tender.requirements).selectinload(Requirement.conditions),
            selectinload(Tender.requirements).selectinload(Requirement.sources),
            selectinload(Tender.requirements).selectinload(Requirement.checks).selectinload(RequirementCheck.evidence),
            selectinload(Tender.required_documents),
            selectinload(Tender.deadlines),
            selectinload(Tender.bid_documents).selectinload(BidDocument.extracted_fields),
            selectinload(Tender.issues),
            selectinload(Tender.tender_documents),
            selectinload(Tender.forms),
            selectinload(Tender.tasks),
        )
    )
    if tender is None:
        return None

    requirements = sorted(tender.requirements, key=lambda item: item.external_id)
    required_documents = sorted(tender.required_documents, key=lambda item: item.name)
    # Dated deadlines chronologically; relative/unparsed ones last.
    deadlines = sorted(tender.deadlines, key=lambda item: (item.due_at is None, item.due_at or datetime.max))
    issues = sorted(tender.issues, key=lambda item: item.created_at, reverse=True)
    bid_documents = sorted(tender.bid_documents, key=lambda item: item.uploaded_at, reverse=True)
    tender_documents = sorted(tender.tender_documents, key=lambda item: item.uploaded_at, reverse=True)
    forms = sorted(tender.forms, key=lambda item: item.name)
    tasks = sorted(tender.tasks, key=lambda item: item.id)

    counts = {status.value: 0 for status in CheckStatus}
    for requirement in requirements:
        counts[requirement.check_status.value] += 1

    mandatory = [item for item in requirements if item.mandatory]
    mandatory_passed = sum(item.check_status == CheckStatus.PASS for item in mandatory)
    docs_present = sum(item.status == CheckStatus.PASS for item in required_documents)
    open_issues = sum(item.status == IssueStatus.OPEN for item in issues)
    forms_total = len(forms)
    unresolved = open_issues + sum(1 for item in requirements if item.check_status == CheckStatus.REVIEW)
    readiness = calculate_readiness(requirements, required_documents, open_issues)

    return {
        "tender": serialize(tender),
        "metrics": {
            "requirements": len(requirements),
            "mandatory": len(mandatory),
            "mandatory_passed": mandatory_passed,
            "required_documents": len(required_documents),
            "documents_present": docs_present,
            "open_issues": open_issues,
            "readiness": readiness,
            "checks": counts,
            "forms": forms_total,
            "unresolved": unresolved,
        },
        "requirements": [serialize_requirement(item) for item in requirements],
        "required_documents": [serialize(item) for item in required_documents],
        "deadlines": [serialize(item) for item in deadlines],
        "bid_documents": [serialize_bid_document(item) for item in bid_documents],
        "issues": [serialize(item) for item in issues],
        "tender_documents": [serialize(item) for item in tender_documents],
        "forms": [serialize(item) for item in forms],
        "tasks": [serialize(item) for item in tasks],
        "submission": build_submission(requirements, required_documents, issues, readiness),
        "bid_analysis": latest_bid_analysis(db, tender_id),
    }


def apply_extraction(db: Session, payload: ExtractionPayload) -> dict:
    """Store a Person 1 extraction result for a tender.

    Requirements are upserted by external_id; deadlines and forms are
    replaced, because an extraction represents the current tender state.
    """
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


def apply_compliance(db: Session, payload: CompliancePayload) -> dict:
    """Store compliance decisions (rollup status plus granular checks)."""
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


def latest_bid_analysis(db: Session, tender_id: int) -> dict | None:
    run = db.scalar(
        select(ComplianceRun)
        .where(ComplianceRun.tender_id == tender_id, ComplianceRun.kind == "bid_analysis")
        .order_by(ComplianceRun.id.desc())
        .limit(1)
    )
    return serialize(run) if run else None


def calculate_readiness(
    requirements: list[Requirement],
    required_documents: list[RequiredDocument],
    open_issue_count: int,
) -> int:
    mandatory = [item for item in requirements if item.mandatory]
    requirement_points = sum(item.check_status == CheckStatus.PASS for item in mandatory)
    document_points = sum(item.status == CheckStatus.PASS for item in required_documents if item.mandatory)
    total = len(mandatory) + sum(item.mandatory for item in required_documents)
    if total == 0:
        return 0
    raw = round(100 * (requirement_points + document_points) / total)
    issue_penalty = min(open_issue_count * 2, 10)
    return max(0, raw - issue_penalty)


def build_submission(
    requirements: list[Requirement],
    documents: list[RequiredDocument],
    issues: list[Issue],
    readiness: int,
) -> dict:
    blockers: list[dict] = []
    warnings: list[dict] = []
    for item in requirements:
        entry = {"id": item.external_id, "message": item.check_reason, "source": item.source_section}
        if item.mandatory and item.check_status in (CheckStatus.MISSING, CheckStatus.FAIL):
            blockers.append(entry)
        elif item.check_status == CheckStatus.REVIEW:
            warnings.append(entry)
    for item in documents:
        entry = {"id": f"DOC-{item.id}", "message": f"{item.name}: {item.note or item.status.value}", "source": item.source_section}
        if item.mandatory and item.status in (CheckStatus.MISSING, CheckStatus.FAIL):
            blockers.append(entry)
        elif item.status == CheckStatus.REVIEW:
            warnings.append(entry)
    for item in issues:
        if item.status == IssueStatus.OPEN:
            warnings.append({"id": f"ISSUE-{item.id}", "message": item.title, "source": "Issue tracker"})
    return {"readiness": readiness, "blockers": blockers, "warnings": warnings}


def record_compliance_run(db: Session, tender_id: int) -> ComplianceRun:
    workspace = load_workspace(db, tender_id)
    if workspace is None:
        raise ValueError("Tender not found")
    run = ComplianceRun(
        tender_id=tender_id,
        score=workspace["submission"]["readiness"],
        blocker_count=len(workspace["submission"]["blockers"]),
        warning_count=len(workspace["submission"]["warnings"]),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def serialize(model: object) -> dict:
    result: dict = {}
    for column in model.__table__.columns:
        value = getattr(model, column.name)
        if hasattr(value, "value"):
            value = value.value
        elif isinstance(value, datetime):
            value = value.replace(tzinfo=timezone.utc).isoformat()
        elif hasattr(value, "isoformat"):
            value = value.isoformat()
        result[column.name] = value
    return result


def serialize_requirement(requirement: Requirement) -> dict:
    result = serialize(requirement)
    result["conditions"] = [serialize(condition) for condition in requirement.conditions]
    result["sources"] = [serialize(source) for source in requirement.sources]
    result["checks"] = [serialize_check(check) for check in sorted(requirement.checks, key=lambda item: item.id)]
    return result


def serialize_check(check: RequirementCheck) -> dict:
    result = serialize(check)
    result["evidence"] = [serialize(item) for item in check.evidence]
    return result


def serialize_bid_document(document: BidDocument) -> dict:
    result = serialize(document)
    result["extracted_fields"] = [serialize(item) for item in document.extracted_fields]
    return result
