# app/product/models/requirements.py

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.product.models.sources import (
    SourceReference,
)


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


class RequirementSource(SourceReference):
    """
    Requirement provenance.

    Same shape as the shared SourceReference
    (document_id, page, block_ids, quote).
    """


class RequirementCondition(BaseModel):
    label: str

    operator: str = "present"

    expected_value: str = ""

    # presence | numeric | certificate | reference |
    # consistency  (shared with the tender workspace)
    check_type: str = "presence"

    field_name: str | None = None

    @field_validator(
        "check_type",
        mode="before",
    )
    @classmethod
    def _normalize_check_type(
        cls,
        value,
    ):

        if value is None:
            return "presence"

        value = str(value).strip().lower()

        # Legacy spelling used by earlier extraction code.
        if value in {"", "present"}:
            return "presence"

        return value

    @field_validator(
        "field_name",
        mode="before",
    )
    @classmethod
    def _blank_field_name_is_none(
        cls,
        value,
    ):

        if value is None:
            return None

        value = str(value).strip()

        return value or None


RequirementScope = Literal[
    "bid_submission", "eligibility", "solution", "contract_delivery", "unspecified"
]


class RawRequirement(BaseModel):
    scope: RequirementScope = "unspecified"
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
    scope: RequirementScope = "unspecified"
    requirement_id: str | None = None

    title: str

    description: str

    requirement_type: RequirementType

    category: RequirementCategory

    required_document: str | None = None

    condition: RequirementCondition | None = None

    conditions: list[
        RequirementCondition
    ] = Field(
        default_factory=list
    )

    sources: list[
        RequirementSource
    ] = Field(
        default_factory=list
    )
