# app/product/contract.py

"""Map Person 1 analysis outputs to Person 2's integration contract.

Person 1 and Person 2 share no code; they meet only at the JSON payloads
defined in tender-workspace/app/schemas.py (ExtractionPayload, CompliancePayload,
FieldExtractionPayload). This module translates Person 1's Pydantic analysis
models into those contract shapes.

Person 2's /extraction endpoint REPLACES deadlines and forms with the
payload's lists, so only build_extraction_payload() (which always carries the
complete requirements, required documents, deadlines and forms of an analysis)
should be posted there; never a partial payload.
"""

from datetime import datetime, timezone

from app.product.grounding import (
    normalize_identifier,
)
from app.product.models.artifacts import (
    RequiredArtifact,
)
from app.product.models.compliance import (
    CheckVerdict,
    ComplianceCheck,
    ComplianceStatus,
    Evidence,
    TenderAnalysis,
)
from app.product.models.deadlines import (
    TenderDeadline,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCondition,
    RequirementSource,
    RequirementType,
)


def condition_to_contract(
    condition: RequirementCondition,
) -> dict:
    """Map a decomposed sub-check to Person 2's ConditionIn shape."""

    return {
        "label": condition.label,
        "operator": condition.operator,
        "expected_value": condition.expected_value,
    }


def source_to_contract(
    source: RequirementSource,
    document_name: str = "",
) -> dict:
    """Map a requirement source to Person 2's RequirementSourceIn shape.

    The parser does not expose section titles for every document type, so
    section is left empty; page and quote are exact.
    """

    return {
        "document": document_name,
        "section": "",
        "page": source.page,
        "quote": source.quote,
    }


def requirement_to_contract(
    requirement: Requirement,
    external_id: str,
    document_name: str = "",
) -> dict:
    """Map a Person 1 requirement to Person 2's RequirementIn shape."""

    source_page = (
        requirement.sources[0].page
        if requirement.sources
        else None
    )

    return {
        "external_id": external_id,
        "category": requirement.category.value,
        "text": requirement.description,
        "mandatory": (
            requirement.requirement_type
            != RequirementType.OPTIONAL
        ),
        "source_document": document_name,
        "source_section": "",
        "source_page": source_page,
        "conditions": [
            condition_to_contract(condition)
            for condition in requirement.conditions
        ],
        "sources": [
            source_to_contract(
                source,
                document_name,
            )
            for source in requirement.sources
        ],
    }


def _claim_unique(
    candidate: str,
    used: set[str],
) -> str:
    """Return candidate, or candidate-2, -3, ... if its key is taken.

    The returned id's key is added to used.
    """

    external_id = candidate
    suffix = 2

    while (normalize_identifier(external_id) or external_id) in used:
        external_id = f"{candidate}-{suffix}"
        suffix += 1

    used.add(normalize_identifier(external_id) or external_id)

    return external_id


def build_requirements_contract(
    analysis: TenderAnalysis,
    document_name: str = "",
) -> list[dict]:
    """Return Person 2 RequirementIn-shaped dicts for all requirements.

    External IDs use the requirement's own id when present, else synthesize
    REQ-001, REQ-002, ... by position. Synthetic IDs are stable only within a
    single run; stable cross-run IDs require the tender's own numbering.

    External IDs are guaranteed unique within the payload: Person 2 upserts by
    external_id without a unique constraint, so a repeated id would create
    duplicate rows. Analyses should be deduplicated (TenderAnalyzer does this);
    any remaining collision gets a "-2", "-3" ... suffix. Synthetic ids never
    shadow a real tender id.
    """

    real_ids = {
        normalize_identifier(requirement.requirement_id)
        for requirement in analysis.requirements
        if requirement.requirement_id
    }

    used: set[str] = set()

    contract_requirements: list[dict] = []

    for index, requirement in enumerate(
        analysis.requirements,
        start=1,
    ):

        if requirement.requirement_id:
            external_id = _claim_unique(
                requirement.requirement_id,
                used,
            )

        else:
            blocked = used | real_ids
            external_id = _claim_unique(
                f"REQ-{index:03d}",
                blocked,
            )
            used.add(normalize_identifier(external_id))

        contract_requirements.append(
            requirement_to_contract(
                requirement,
                external_id,
                document_name,
            )
        )

    return contract_requirements


# =========================================================
# Deadlines
# =========================================================


def _source_section(
    page: int | None,
) -> str:
    """Person 2's deadline/form rows have no page column; the page is the
    most precise location available."""

    return f"p. {page}" if page is not None else ""


def _contract_datetime(
    value: datetime,
) -> datetime:
    """Timezone-aware values are converted to naive UTC (Person 2 stores naive
    datetimes and serves them as UTC). Naive values are local wall-clock times
    as printed in the tender and are passed unchanged."""

    if value.tzinfo is None:
        return value

    return value.astimezone(timezone.utc).replace(tzinfo=None)


def deadline_to_contract(
    deadline: TenderDeadline,
) -> dict | None:
    """Map a deadline to Person 2's DeadlineIn shape.

    DeadlineIn needs one concrete due_at, so only parsed absolute deadlines
    (their moment) and parsed ranges (their end) can be mapped. Relative and
    unparsed deadlines return None; see unmappable_deadlines().
    """

    if not deadline.parsed_ok:
        return None

    if (
        deadline.temporal_kind == "absolute"
        and deadline.date is not None
    ):
        due_at = deadline.date
        label = deadline.title

        if deadline.timezone:
            label = f"{deadline.title} ({deadline.timezone})"

    elif (
        deadline.temporal_kind == "range"
        and deadline.end_date is not None
    ):
        due_at = deadline.end_date
        label = (
            f"{deadline.title} "
            f"({deadline.raw_temporal_expression})"
        )

    else:
        return None

    return {
        "kind": deadline.deadline_type,
        "label": label,
        "due_at": _contract_datetime(due_at).isoformat(),
        "source_section": _source_section(deadline.page),
    }


def unmappable_deadlines(
    analysis: TenderAnalysis,
) -> list[TenderDeadline]:
    """Deadlines Person 2's DeadlineIn cannot represent (relative or
    unparsed). They are not silently dropped: callers should surface them
    for review."""

    return [
        deadline
        for deadline in analysis.deadlines
        if deadline_to_contract(deadline) is None
    ]


# =========================================================
# Artifacts -> forms / required documents
# =========================================================


def is_form(
    artifact: RequiredArtifact,
) -> bool:
    """Forms are artifacts typed as forms or carrying their own id."""

    return (
        artifact.artifact_type == "form"
        or bool(artifact.artifact_id)
    )


def artifact_to_form_contract(
    artifact: RequiredArtifact,
) -> dict:
    """Map a form artifact to Person 2's FormIn shape.

    signature_required is left to Person 2's default: signature duties are
    requirements, not something artifact extraction determines.
    """

    return {
        "name": artifact.name,
        "form_id": artifact.artifact_id or "",
        "source_section": _source_section(artifact.page),
        "fields_required": [],
    }


def artifact_to_required_document_contract(
    artifact: RequiredArtifact,
) -> dict:
    """Map a non-form artifact to Person 2's RequiredDocumentIn shape."""

    return {
        "name": artifact.name,
        "source_section": _source_section(artifact.page),
        "mandatory": artifact.requirement_type == "required",
    }


# =========================================================
# Full extraction payload
# =========================================================


def build_extraction_payload(
    analysis: TenderAnalysis,
    tender_id: int,
    *,
    document_name: str = "",
) -> dict:
    """Assemble Person 2's complete ExtractionPayload.

    Always contains every list, because Person 2 replaces deadlines and forms
    on ingest. Deadlines that cannot be represented are reported by
    unmappable_deadlines().
    """

    forms: list[dict] = []
    required_documents: list[dict] = []
    seen_documents: set[str] = set()

    for artifact in analysis.artifacts:

        if is_form(artifact):
            forms.append(
                artifact_to_form_contract(artifact)
            )
            continue

        # Person 2 upserts required documents by name.
        key = " ".join(
            artifact.name.casefold().split()
        )

        if key in seen_documents:
            continue

        seen_documents.add(key)

        required_documents.append(
            artifact_to_required_document_contract(
                artifact
            )
        )

    deadlines = [
        mapped
        for mapped in (
            deadline_to_contract(deadline)
            for deadline in analysis.deadlines
        )
        if mapped is not None
    ]

    return {
        "tender_id": tender_id,
        "requirements": build_requirements_contract(
            analysis,
            document_name,
        ),
        "required_documents": required_documents,
        "deadlines": deadlines,
        "forms": forms,
    }


# =========================================================
# Compliance
# =========================================================


def check_evidence_to_contract(
    evidence: Evidence,
) -> dict:
    """Map a checker Evidence to Person 2's RequirementCheckEvidenceIn shape."""

    return {
        "document_name": evidence.document_name,
        "quote": evidence.quote,
        "page": evidence.page,
        "score": evidence.score,
    }


def check_verdict_to_contract(
    verdict: CheckVerdict,
) -> dict:
    """Map a CheckVerdict to Person 2's RequirementCheckIn shape."""

    return {
        "check_type": verdict.check_type
        or "presence",
        "label": verdict.label,
        "status": verdict.status.value,
        "reason": verdict.reason,
        "expected_value": verdict.expected_value,
        "actual_value": verdict.actual_value,
        "evidence": [
            check_evidence_to_contract(item)
            for item in verdict.evidence
        ],
    }


_COMPLIANCE_STATUS_MAP = {
    ComplianceStatus.COMPLIANT: "PASS",
    ComplianceStatus.NON_COMPLIANT: "FAIL",
    ComplianceStatus.PARTIAL: "REVIEW",
    ComplianceStatus.MISSING: "MISSING",
    ComplianceStatus.REVIEW_REQUIRED: "REVIEW",
}


def compliance_check_to_contract(
    check: ComplianceCheck,
) -> dict:
    """Map a ComplianceCheck to Person 2's ComplianceResultIn shape.

    The rollup status is mapped to Person 2's CheckStatus, and the granular
    deterministic verdicts are carried in `checks`.
    """

    evidence_document = ""

    if check.evidence:
        evidence_document = (
            check.evidence[0].document_id
            or ""
        )

    return {
        "requirement_external_id": (
            check.requirement_id or ""
        ),
        "status": _COMPLIANCE_STATUS_MAP.get(
            check.status,
            "REVIEW",
        ),
        "reason": check.reason,
        "evidence_document": evidence_document,
        "evidence_page": None,
        "checks": [
            check_verdict_to_contract(verdict)
            for verdict in check.checks
        ],
    }
