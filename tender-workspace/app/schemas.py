from datetime import date, datetime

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


class RequirementIn(BaseModel):
    external_id: str
    category: str
    text: str
    mandatory: bool = True
    source_document: str = ""
    source_section: str = ""
    source_page: int | None = None
    conditions: list[ConditionIn] = Field(default_factory=list)


class RequiredDocumentIn(BaseModel):
    name: str
    source_section: str = ""
    mandatory: bool = True


class DeadlineIn(BaseModel):
    kind: str
    label: str
    due_at: datetime
    source_section: str = ""


class ExtractionPayload(BaseModel):
    tender_id: int
    requirements: list[RequirementIn] = Field(default_factory=list)
    required_documents: list[RequiredDocumentIn] = Field(default_factory=list)
    deadlines: list[DeadlineIn] = Field(default_factory=list)


class ComplianceResultIn(BaseModel):
    requirement_external_id: str
    status: CheckStatus
    reason: str
    evidence_document: str = ""
    evidence_page: int | None = None


class CompliancePayload(BaseModel):
    tender_id: int
    results: list[ComplianceResultIn]


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
