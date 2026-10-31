from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .models import CheckStatus, IssueStatus, WorkStatus


class TenderCreate(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    authority: str = ""
    reference_number: str = ""
    description: str = ""


class RequirementUpdate(BaseModel):
    owner: str | None = None
    work_status: WorkStatus | None = None
    due_date: date | None = None
    comment: str | None = None


class RequiredDocumentUpdate(BaseModel):
    uploaded_filename: str | None = None
    status: CheckStatus | None = None
    note: str | None = None


class IssueCreate(BaseModel):
    requirement_id: int | None = None
    title: str = Field(min_length=3, max_length=250)
    question: str = Field(min_length=3)
    owner: str = "Unassigned"


class IssueUpdate(BaseModel):
    answer: str | None = None
    owner: str | None = None
    status: IssueStatus | None = None


class ConditionIn(BaseModel):
    label: str
    operator: str = "present"
    expected_value: str = ""


class RequirementSourceIn(BaseModel):
    document: str = ""
    section: str = ""
    page: int | None = None
    quote: str = ""


class RequirementIn(BaseModel):
    scope: Literal["bid_submission", "eligibility", "solution", "contract_delivery", "unspecified"] = "unspecified"
    external_id: str
    category: str
    text: str
    mandatory: bool = True
    source_document: str = ""
    source_section: str = ""
    source_page: int | None = None
    conditions: list[ConditionIn] = Field(default_factory=list)
    sources: list[RequirementSourceIn] = Field(default_factory=list)


class RequiredDocumentIn(BaseModel):
    delivery_stage: str = "bid_submission"
    condition: str = ""
    alternatives: list[str] = Field(default_factory=list)
    sources: list[RequirementSourceIn] = Field(default_factory=list)
    status: CheckStatus = CheckStatus.MISSING
    name: str
    source_section: str = ""
    mandatory: bool = True
    note: str = ""


class FormIn(BaseModel):
    delivery_stage: str = "bid_submission"
    condition: str = ""
    signature_sources: list[RequirementSourceIn] = Field(default_factory=list)
    status: CheckStatus = CheckStatus.MISSING
    name: str
    form_id: str = ""
    source_section: str = ""
    fields_required: list[str] = Field(default_factory=list)
    signature_required: bool = False
    note: str = ""


class DeadlineIn(BaseModel):
    relative_to: str | None = None
    offset_value: int | None = None
    offset_unit: str | None = None
    offset_direction: str | None = None
    has_time: bool = False
    kind: str
    label: str
    due_at: datetime | None = None
    temporal_kind: str = "absolute"
    raw_expression: str = ""
    page: int | None = None
    source_section: str = ""


class ExtractionPayload(BaseModel):
    source_document: str = ""
    tender_id: int
    requirements: list[RequirementIn] = Field(default_factory=list)
    required_documents: list[RequiredDocumentIn] = Field(default_factory=list)
    deadlines: list[DeadlineIn] = Field(default_factory=list)
    forms: list[FormIn] = Field(default_factory=list)


class RequirementCheckEvidenceIn(BaseModel):
    document_name: str = ""
    quote: str = ""
    page: int | None = None
    score: float | None = None


class RequirementCheckIn(BaseModel):
    check_type: str = "presence"
    label: str = ""
    status: CheckStatus = CheckStatus.REVIEW
    reason: str = ""
    expected_value: str = ""
    actual_value: str = ""
    evidence: list[RequirementCheckEvidenceIn] = Field(default_factory=list)


class ComplianceResultIn(BaseModel):
    requirement_external_id: str
    status: CheckStatus
    reason: str
    evidence_document: str = ""
    evidence_page: int | None = None
    checks: list[RequirementCheckIn] = Field(default_factory=list)


class CompliancePayload(BaseModel):
    tender_id: int
    results: list[ComplianceResultIn]


class ExtractedFieldIn(BaseModel):
    bid_document_filename: str
    field_name: str
    field_value: str = ""
    value_type: str = "string"
    page: int | None = None
    confidence: float | None = None
    source_quote: str = ""


class FieldExtractionPayload(BaseModel):
    tender_id: int
    fields: list[ExtractedFieldIn] = Field(default_factory=list)


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
