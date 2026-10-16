# app/product/models/deadlines.py

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.product.models.sources import (
    SourceReference,
)


TemporalKind = Literal[
    "absolute",
    "range",
    "relative",
]


# Semantic category of a deadline. Chosen by the LLM;
# a closed set keeps deduplication and downstream
# grouping deterministic.
DeadlineType = Literal[
    "submission",
    "clarification_request",
    "clarification_response",
    "publication",
    "bid_validity",
    "presentation",
    "site_visit",
    "award",
    "contract_start",
    "contract_end",
    "delivery",
    "milestone",
    "reporting",
    "notification",
    "service_level",
    "other",
]


OffsetUnit = Literal[
    "minutes",
    "hours",
    "days",
    "business_days",
    "weeks",
    "months",
    "years",
]


OffsetDirection = Literal[
    "before",
    "after",
]


class RawTenderDeadline(BaseModel):
    """
    LLM output. Contains only semantic interpretation and
    verbatim source text; no converted dates.
    """

    title: str

    deadline_type: DeadlineType

    temporal_kind: TemporalKind

    # Verbatim temporal expression, e.g. the date, the
    # date and time, the period or the relative phrase.
    raw_temporal_expression: str

    relative_expression: str | None = None

    # The event a relative deadline is measured from.
    relative_to: str | None = None

    # Structured reading of a relative deadline.
    offset_value: int | None = None

    offset_unit: OffsetUnit | None = None

    offset_direction: OffsetDirection | None = None

    source_quote: str


class DeadlineExtraction(BaseModel):
    deadlines: list[
        RawTenderDeadline
    ] = Field(
        default_factory=list
    )


class TenderDeadline(BaseModel):
    title: str

    deadline_type: DeadlineType

    temporal_kind: TemporalKind

    # Absolute: the moment. Naive (local wall-clock time)
    # unless the source states an exact UTC offset.
    date: datetime | None = None

    start_date: datetime | None = None

    end_date: datetime | None = None

    # Whether the source gave a time of day for date /
    # start_date and for end_date respectively. Without
    # it the value is the start of the day.
    has_time: bool = False

    end_has_time: bool = False

    # Time-zone label printed in the source (e.g. "CET",
    # "UTC", "+02:00").
    timezone: str | None = None

    relative_expression: str | None = None

    relative_to: str | None = None

    offset_value: int | None = None

    offset_unit: OffsetUnit | None = None

    offset_direction: OffsetDirection | None = None

    # Exact source text of the temporal expression.
    raw_temporal_expression: str

    # Primary evidence (first source); kept for callers
    # that read a single quote/page.
    source_quote: str

    page: int | None = None

    block_ids: list[str] = Field(
        default_factory=list
    )

    # Every place this deadline is stated. Duplicates
    # merged by deduplication keep all their sources.
    sources: list[SourceReference] = Field(
        default_factory=list
    )

    parsed_ok: bool = True

    # Why parsing was incomplete; None when parsed_ok.
    parse_issue: str | None = None
