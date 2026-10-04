# app/product/models/requirements.py

from enum import Enum

from pydantic import BaseModel, Field


class RequirementType(
    str,
    Enum,
):
    REQUIRED = "required"
    OPTIONAL = "optional"
    CONDITIONAL = "conditional"


class RequirementCategory(
    str,
    Enum,
):
    ADMINISTRATIVE = "administrative"
    FINANCIAL = "financial"
    LEGAL = "legal"
    TECHNICAL = "technical"
    SECURITY = "security"
    EXPERIENCE = "experience"
    STAFFING = "staffing"
    COMMERCIAL = "commercial"
    DELIVERY = "delivery"
    OTHER = "other"


class RequirementSource(BaseModel):
    page: int | None = None

    block_ids: list[str] = Field(
        default_factory=list
    )

    quote: str


class RequirementCondition(BaseModel):
    description: str


class RawRequirement(BaseModel):
    requirement_id: str | None = None

    title: str

    description: str

    requirement_type: RequirementType

    category: RequirementCategory

    required_document: str | None = None

    condition: str | None = None

    evidence_anchor: str


class RequirementExtraction(BaseModel):
    requirements: list[
        RawRequirement
    ] = Field(
        default_factory=list
    )


class Requirement(BaseModel):
    requirement_id: str | None = None

    title: str

    description: str

    requirement_type: RequirementType

    category: RequirementCategory

    required_document: str | None = None

    condition: RequirementCondition | None = None

    sources: list[
        RequirementSource
    ] = Field(
        default_factory=list
    )