from pydantic import BaseModel, Field

from app.core.enums import ComplianceStatus


class Evidence(BaseModel):
    document_id: str

    filename: str

    page: int | None = None

    quote: str

    score: float | None = None


class ComplianceCheck(BaseModel):
    requirement_id: str

    status: ComplianceStatus

    explanation: str

    confidence: float

    evidence: list[Evidence] = Field(
        default_factory=list
    )

    issues: list[str] = Field(
        default_factory=list
    )