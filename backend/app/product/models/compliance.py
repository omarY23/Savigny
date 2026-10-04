# app/product/models/compliance.py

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