# app/product/normalization/deadlines.py

import re
from datetime import datetime

from dateutil import parser as date_parser

from app.product.models.deadlines import (
    RawTenderDeadline,
    TenderDeadline,
)


def _parse_datetime(
    value: str,
) -> datetime | None:

    value = value.strip()

    if not value:
        return None

    try:
        return date_parser.parse(
            value,
            fuzzy=True,
            dayfirst=True,
        )

    except (
        ValueError,
        OverflowError,
        TypeError,
    ):
        return None


def _split_range(
    expression: str,
) -> tuple[str, str] | None:

    candidates = [
        r"\s+[–—]\s+",
        r"\s+-\s+",
        r"\s+to\s+",
    ]

    for pattern in candidates:

        parts = re.split(
            pattern,
            expression,
            maxsplit=1,
            flags=re.IGNORECASE,
        )

        if len(parts) == 2:
            return (
                parts[0].strip(),
                parts[1].strip(),
            )

    return None


def normalize_deadline(
    raw: RawTenderDeadline,
    *,
    page: int | None,
    block_ids: list[str],
) -> TenderDeadline | None:

    expression = (
        raw.raw_temporal_expression
        or ""
    ).strip()

    quote = (
        raw.source_quote
        or ""
    ).strip()

    if not expression:
        return None

    if not quote:
        return None

    if raw.temporal_kind == "relative":

        return TenderDeadline(
            title=raw.title.strip(),
            deadline_type=(
                raw.deadline_type.strip()
            ),
            temporal_kind="relative",
            relative_expression=(
                raw.relative_expression
                or expression
            ),
            relative_to=(
                raw.relative_to
            ),
            raw_temporal_expression=(
                expression
            ),
            source_quote=quote,
            page=page,
            block_ids=block_ids,
            parsed_ok=True,
        )

    if raw.temporal_kind == "absolute":

        parsed = _parse_datetime(
            expression
        )

        return TenderDeadline(
            title=raw.title.strip(),
            deadline_type=(
                raw.deadline_type.strip()
            ),
            temporal_kind="absolute",
            date=parsed,
            raw_temporal_expression=(
                expression
            ),
            source_quote=quote,
            page=page,
            block_ids=block_ids,
            parsed_ok=(
                parsed is not None
            ),
        )

    if raw.temporal_kind == "range":

        split = _split_range(
            expression
        )

        start_date = None
        end_date = None

        if split:

            start_date = (
                _parse_datetime(
                    split[0]
                )
            )

            end_date = (
                _parse_datetime(
                    split[1]
                )
            )

        return TenderDeadline(
            title=raw.title.strip(),
            deadline_type=(
                raw.deadline_type.strip()
            ),
            temporal_kind="range",
            start_date=start_date,
            end_date=end_date,
            raw_temporal_expression=(
                expression
            ),
            source_quote=quote,
            page=page,
            block_ids=block_ids,
            parsed_ok=(
                start_date is not None
                and end_date is not None
            ),
        )

    return None