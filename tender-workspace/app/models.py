from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, Enum as SqlEnum, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class WorkStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    IN_PROGRESS = "IN_PROGRESS"
    REVIEW = "REVIEW"
    DONE = "DONE"


class CheckStatus(str, Enum):
    PASS = "PASS"
    MISSING = "MISSING"
    REVIEW = "REVIEW"
    FAIL = "FAIL"


class IssueStatus(str, Enum):
    OPEN = "OPEN"
    ANSWERED = "ANSWERED"
    CLOSED = "CLOSED"


class Tender(Base):
    __tablename__ = "tenders"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(250))
    authority: Mapped[str] = mapped_column(String(250), default="")
    reference_number: Mapped[str] = mapped_column(String(100), default="")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    requirements: Mapped[list[Requirement]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    required_documents: Mapped[list[RequiredDocument]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    deadlines: Mapped[list[TenderDeadline]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    bid_documents: Mapped[list[BidDocument]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    issues: Mapped[list[Issue]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    tender_documents: Mapped[list[TenderDocument]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    forms: Mapped[list[TenderForm]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    tasks: Mapped[list[Task]] = relationship(back_populates="tender", cascade="all, delete-orphan")
    compliance_runs: Mapped[list[ComplianceRun]] = relationship(back_populates="tender", cascade="all, delete-orphan")


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    external_id: Mapped[str] = mapped_column(String(50), index=True)
    category: Mapped[str] = mapped_column(String(80), default="Administrative")
    scope: Mapped[str] = mapped_column(String(30), default="unspecified")
    text: Mapped[str] = mapped_column(Text)
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    source_document: Mapped[str] = mapped_column(String(250), default="")
    source_section: Mapped[str] = mapped_column(String(100), default="")
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    owner: Mapped[str] = mapped_column(String(120), default="Unassigned")
    work_status: Mapped[WorkStatus] = mapped_column(SqlEnum(WorkStatus), default=WorkStatus.NOT_STARTED)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    comment: Mapped[str] = mapped_column(Text, default="")
    check_status: Mapped[CheckStatus] = mapped_column(SqlEnum(CheckStatus), default=CheckStatus.REVIEW)
    check_reason: Mapped[str] = mapped_column(Text, default="Awaiting compliance check")
    evidence_document: Mapped[str] = mapped_column(String(250), default="")
    evidence_page: Mapped[int | None] = mapped_column(Integer, nullable=True)

    tender: Mapped[Tender] = relationship(back_populates="requirements")
    conditions: Mapped[list[RequirementCondition]] = relationship(back_populates="requirement", cascade="all, delete-orphan")
    sources: Mapped[list[RequirementSource]] = relationship(back_populates="requirement", cascade="all, delete-orphan")
    checks: Mapped[list[RequirementCheck]] = relationship(back_populates="requirement", cascade="all, delete-orphan")


class RequirementCondition(Base):
    __tablename__ = "requirement_conditions"

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), index=True)
    label: Mapped[str] = mapped_column(String(300))
    operator: Mapped[str] = mapped_column(String(30), default="present")
    expected_value: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[CheckStatus] = mapped_column(SqlEnum(CheckStatus), default=CheckStatus.REVIEW)

    requirement: Mapped[Requirement] = relationship(back_populates="conditions")


class RequiredDocument(Base):
    __tablename__ = "required_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    name: Mapped[str] = mapped_column(String(250))
    source_document: Mapped[str] = mapped_column(String(250), default="")
    delivery_stage: Mapped[str] = mapped_column(String(40), default="unspecified")
    condition: Mapped[str] = mapped_column(Text, default="")
    alternatives: Mapped[list] = mapped_column(JSON, default=list)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    source_section: Mapped[str] = mapped_column(String(100), default="")
    mandatory: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_filename: Mapped[str] = mapped_column(String(250), default="")
    status: Mapped[CheckStatus] = mapped_column(SqlEnum(CheckStatus), default=CheckStatus.MISSING)
    note: Mapped[str] = mapped_column(Text, default="")

    tender: Mapped[Tender] = relationship(back_populates="required_documents")


class TenderDeadline(Base):
    __tablename__ = "tender_deadlines"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    kind: Mapped[str] = mapped_column(String(80))
    label: Mapped[str] = mapped_column(String(200))
    # None for relative/unparsed deadlines ("within 20 working days after
    # award"); raw_expression then carries the verbatim tender text.
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    temporal_kind: Mapped[str] = mapped_column(String(20), default="absolute")
    has_time: Mapped[bool] = mapped_column(Boolean, default=False)
    relative_to: Mapped[str | None] = mapped_column(Text, nullable=True)
    offset_value: Mapped[int | None] = mapped_column(Integer, nullable=True)
    offset_unit: Mapped[str | None] = mapped_column(String(30), nullable=True)
    offset_direction: Mapped[str | None] = mapped_column(String(20), nullable=True)
    raw_expression: Mapped[str] = mapped_column(Text, default="")
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_section: Mapped[str] = mapped_column(String(100), default="")

    tender: Mapped[Tender] = relationship(back_populates="deadlines")


class BidDocument(Base):
    __tablename__ = "bid_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    filename: Mapped[str] = mapped_column(String(250))
    stored_path: Mapped[str] = mapped_column(String(500))
    document_type: Mapped[str] = mapped_column(String(80), default="Unclassified")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processing_status: Mapped[str] = mapped_column(String(40), default="UPLOADED")

    tender: Mapped[Tender] = relationship(back_populates="bid_documents")
    extracted_fields: Mapped[list[ExtractedField]] = relationship(back_populates="bid_document", cascade="all, delete-orphan")


class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    requirement_id: Mapped[int | None] = mapped_column(ForeignKey("requirements.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(250))
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text, default="")
    owner: Mapped[str] = mapped_column(String(120), default="Unassigned")
    status: Mapped[IssueStatus] = mapped_column(SqlEnum(IssueStatus), default=IssueStatus.OPEN)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    tender: Mapped[Tender] = relationship(back_populates="issues")


class ComplianceRun(Base):
    __tablename__ = "compliance_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    score: Mapped[float] = mapped_column(Float, default=0)
    blocker_count: Mapped[int] = mapped_column(Integer, default=0)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # "submission_check": readiness snapshot; "bid_analysis": automated
    # compliance check of the uploaded bid documents by the Person 1 engine.
    kind: Mapped[str] = mapped_column(String(30), default="submission_check")
    status: Mapped[str] = mapped_column(String(20), default="done")
    progress_done: Mapped[int] = mapped_column(Integer, default=0)
    progress_total: Mapped[int] = mapped_column(Integer, default=0)
    analysis_detail: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str] = mapped_column(Text, default="")

    tender: Mapped[Tender] = relationship(back_populates="compliance_runs")


class TenderDocument(Base):
    """A source document that belongs to the tender itself (the uploaded tender PDFs).

    Distinct from BidDocument, which tracks the bidder's submitted evidence.
    """

    __tablename__ = "tender_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    filename: Mapped[str] = mapped_column(String(250))
    stored_path: Mapped[str] = mapped_column(String(500), default="")
    document_type: Mapped[str] = mapped_column(String(80), default="tender")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Analysis by the Person 1 engine: pending -> running -> done | failed.
    analysis_status: Mapped[str] = mapped_column(String(20), default="pending")
    analysis_done: Mapped[int] = mapped_column(Integer, default=0)
    analysis_total: Mapped[int] = mapped_column(Integer, default=0)
    analysis_detail: Mapped[dict] = mapped_column(JSON, default=dict)
    analysis_error: Mapped[str] = mapped_column(Text, default="")
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    tender: Mapped[Tender] = relationship(back_populates="tender_documents")


class RequirementSource(Base):
    """Provenance for a requirement: where in the tender it was found.

    A requirement can be grounded in more than one source location.
    """

    __tablename__ = "requirement_sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), index=True)
    document: Mapped[str] = mapped_column(String(250), default="")
    section: Mapped[str] = mapped_column(String(100), default="")
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quote: Mapped[str] = mapped_column(Text, default="")

    requirement: Mapped[Requirement] = relationship(back_populates="sources")


class TenderForm(Base):
    """A form detected in the tender that the bidder must complete (e.g. Formblatt 124)."""

    __tablename__ = "tender_forms"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    name: Mapped[str] = mapped_column(String(250))
    form_id: Mapped[str] = mapped_column(String(100), default="")
    source_section: Mapped[str] = mapped_column(String(100), default="")
    fields_required: Mapped[list] = mapped_column(JSON, default=list)
    signature_required: Mapped[bool] = mapped_column(Boolean, default=False)
    signature_sources: Mapped[list] = mapped_column(JSON, default=list)
    delivery_stage: Mapped[str] = mapped_column(String(40), default="unspecified")
    condition: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[CheckStatus] = mapped_column(SqlEnum(CheckStatus), default=CheckStatus.MISSING)
    uploaded_filename: Mapped[str] = mapped_column(String(250), default="")
    note: Mapped[str] = mapped_column(Text, default="")

    tender: Mapped[Tender] = relationship(back_populates="forms")


class RequirementCheck(Base):
    """A single automated check performed against a requirement's evidence.

    check_type examples: presence, numeric, certificate, reference, consistency, form.
    The parent Requirement.check_status remains the rollup; these are the granular
    decisions produced by Person 1's compliance engine.
    """

    __tablename__ = "requirement_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), index=True)
    check_type: Mapped[str] = mapped_column(String(40), default="presence")
    label: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[CheckStatus] = mapped_column(SqlEnum(CheckStatus), default=CheckStatus.REVIEW)
    reason: Mapped[str] = mapped_column(Text, default="")
    expected_value: Mapped[str] = mapped_column(String(200), default="")
    actual_value: Mapped[str] = mapped_column(String(200), default="")

    requirement: Mapped[Requirement] = relationship(back_populates="checks")
    evidence: Mapped[list[CheckEvidence]] = relationship(back_populates="requirement_check", cascade="all, delete-orphan")


class CheckEvidence(Base):
    """Evidence that backs a single RequirementCheck (a quote in a bid document)."""

    __tablename__ = "check_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    requirement_check_id: Mapped[int] = mapped_column(ForeignKey("requirement_checks.id"), index=True)
    bid_document_id: Mapped[int | None] = mapped_column(ForeignKey("bid_documents.id"), nullable=True)
    document_name: Mapped[str] = mapped_column(String(250), default="")
    quote: Mapped[str] = mapped_column(Text, default="")
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)

    requirement_check: Mapped[RequirementCheck] = relationship(back_populates="evidence")


class ExtractedField(Base):
    """A structured field extracted from a bid document.

    Used for cross-document consistency checks (e.g. employee count, company name,
    VAT ID, turnover) compared across multiple bid documents.
    """

    __tablename__ = "extracted_fields"

    id: Mapped[int] = mapped_column(primary_key=True)
    bid_document_id: Mapped[int] = mapped_column(ForeignKey("bid_documents.id"), index=True)
    field_name: Mapped[str] = mapped_column(String(100))
    field_value: Mapped[str] = mapped_column(Text, default="")
    value_type: Mapped[str] = mapped_column(String(30), default="string")
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_quote: Mapped[str] = mapped_column(Text, default="")

    bid_document: Mapped[BidDocument] = relationship(back_populates="extracted_fields")


class Task(Base):
    """A general work task in the tender workspace (beyond per-requirement tracking)."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    title: Mapped[str] = mapped_column(String(250))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(80), default="General")
    owner: Mapped[str] = mapped_column(String(120), default="Unassigned")
    status: Mapped[WorkStatus] = mapped_column(SqlEnum(WorkStatus), default=WorkStatus.NOT_STARTED)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    requirement_id: Mapped[int | None] = mapped_column(ForeignKey("requirements.id"), nullable=True)

    tender: Mapped[Tender] = relationship(back_populates="tasks")
