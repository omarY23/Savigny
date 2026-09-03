from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import (
    RequirementCategory,
    RequirementType,
)


class RequirementCondition(BaseModel):
    field: str

    operator: str | None = None

    value: str | float | int | None = None

    unit: str | None = None

    description: str


class RequirementSource(BaseModel):
    document_id: str

    filename: str

    page: int | None = None

    section: str | None = None

    quote: str


class Requirement(BaseModel):
    id: str

    title: str

    description: str

    requirement_type: RequirementType

    category: RequirementCategory

    required_document: str | None = None

    deadline: datetime | None = None

    conditions: list[RequirementCondition] = Field(
        default_factory=list
    )

    sources: list[RequirementSource] = Field(
        default_factory=list
    )