# app/product/models/compliance.py

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field

from app.product.models.artifacts import (
    RequiredArtifact,
)
from app.product.models.deadlines import (
    TenderDeadline,
)
from app.product.models.requirements import (
    Requirement,
)


class ComplianceStatus(
    str,
    Enum,
):
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    PARTIAL = "partial"
    MISSING = "missing"
    REVIEW_REQUIRED = "review_required"


class EvidenceMatch(BaseModel):
    document_id: str | None = None

    chunk_id: str | None = None

    quote: str

    score: float = 0.0


class CheckStatus(
    str,
    Enum,
):
    PASS = "PASS"
    FAIL = "FAIL"
    REVIEW = "REVIEW"
    MISSING = "MISSING"


class Evidence(BaseModel):
    document_name: str = ""

    quote: str = ""

    page: int | None = None

    score: float | None = None


class CheckVerdict(BaseModel):
    status: CheckStatus

    label: str = ""

    reason: str

    check_type: str = ""

    expected_value: str = ""

    actual_value: str = ""

    evidence: list[
        Evidence
    ] = Field(
        default_factory=list
    )


class ExtractedField(BaseModel):
    field_name: str

    value: str = ""

    value_type: str = "string"

    source_quote: str = ""

    page: int | None = None

    document_name: str = ""

    confidence: float | None = None


class ReferenceRecord(BaseModel):
    customer: str = ""

    project_value: float | None = None

    project_year: int | None = None

    is_public_sector: bool | None = None

    document_name: str = ""

    quote: str = ""

    page: int | None = None


class ReferenceCriteria(BaseModel):
    min_count: int = 0

    max_age_years: int | None = None

    min_value: float | None = None

    require_public_sector: bool = False

    reference_date: date | None = None


class ComplianceCheck(BaseModel):
    requirement_id: str | None = None

    requirement_title: str

    status: ComplianceStatus

    reason: str

    evidence: list[
        EvidenceMatch
    ] = Field(
        default_factory=list
    )

    checks: list[
        CheckVerdict
    ] = Field(
        default_factory=list
    )


class TenderAnalysis(BaseModel):
    requirements: list[
        Requirement
    ] = Field(
        default_factory=list
    )

    deadlines: list[
        TenderDeadline
    ] = Field(
        default_factory=list
    )

    artifacts: list[
        RequiredArtifact
    ] = Field(
        default_factory=list
    )

    compliance_checks: list[
        ComplianceCheck
    ] = Field(
        default_factory=list
    )