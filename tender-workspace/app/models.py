from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from sqlalchemy import Boolean, Date, DateTime, Enum as SqlEnum, Float, ForeignKey, Integer, String, Text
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


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_id: Mapped[int] = mapped_column(ForeignKey("tenders.id"), index=True)
    external_id: Mapped[str] = mapped_column(String(50), index=True)
    category: Mapped[str] = mapped_column(String(80), default="Administrative")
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
    due_at: Mapped[datetime] = mapped_column(DateTime)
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
