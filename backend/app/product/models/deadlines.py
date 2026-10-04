# app/product/models/deadlines.py

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


TemporalKind = Literal[
    "absolute",
    "range",
    "relative",
]


class RawTenderDeadline(BaseModel):
    title: str

    deadline_type: str

    temporal_kind: TemporalKind

    raw_temporal_expression: str

    relative_expression: str | None = None

    relative_to: str | None = None

    source_quote: str


class DeadlineExtraction(BaseModel):
    deadlines: list[
        RawTenderDeadline
    ] = Field(
        default_factory=list
    )


class TenderDeadline(BaseModel):
    title: str

    deadline_type: str

    temporal_kind: TemporalKind

    date: datetime | None = None

    start_date: datetime | None = None

    end_date: datetime | None = None

    relative_expression: str | None = None

    relative_to: str | None = None

    raw_temporal_expression: str

    source_quote: str

    page: int | None = None

    block_ids: list[str] = Field(
        default_factory=list
    )

    parsed_ok: bool = True