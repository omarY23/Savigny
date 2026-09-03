from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class RawTenderDeadline(BaseModel):
    """What we ask the LLM for. Only the two fields that carry actual
    evidence are required; title/deadline_type/temporal_kind are inferred
    in code if the model omits them under free-form generation."""

    title: str = ""
    deadline_type: str = ""
    temporal_kind: Literal["absolute", "range", "relative"] | None = None
    raw_temporal_expression: str  # exact wording from source, LLM's core job
    relative_expression: str | None = None
    relative_to: str | None = None
    source_quote: str


class DeadlineExtraction(BaseModel):
    deadlines: list[RawTenderDeadline]


# Final, fully-resolved model used downstream — built by normalize_deadline(), not the LLM
class TenderDeadline(BaseModel):
    title: str
    deadline_type: str
    temporal_kind: Literal["absolute", "range", "relative"]
    date: datetime | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    relative_expression: str | None = None
    relative_to: str | None = None
    raw_temporal_expression: str
    source_quote: str
    page: int | None = None
    parsed_ok: bool = True  # flag items we couldn't confidently parse, instead of dropping/crashing