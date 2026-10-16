from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .models import (
    BidDocument,
    CheckStatus,
    ComplianceRun,
    Issue,
    IssueStatus,
    Requirement,
    RequirementCheck,
    RequiredDocument,
    Tender,
    TenderDocument,
    TenderForm,
    Task,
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
    deadlines = sorted(tender.deadlines, key=lambda item: item.due_at)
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
    }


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
