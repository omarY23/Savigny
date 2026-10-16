# app/product/normalization/deadlines.py

"""
Deterministic normalization of LLM-identified deadlines.

The LLM decides *what* a temporal expression means
(kind, type, the event a relative deadline refers to).
This module decides *which* dates and times it states,
using TemporalParser only. Nothing is guessed: when the
expression cannot be read unambiguously the deadline is
kept, marked parsed_ok=False and given a parse_issue so it
can be reviewed instead of silently disappearing.
"""

import re
from datetime import date, datetime, time, timezone

from app.product.models.deadlines import (
    RawTenderDeadline,
    TenderDeadline,
)
from app.product.models.sources import (
    SourceReference,
)
from app.product.normalization.temporal import (
    TemporalParser,
    TemporalScan,
)


_DEFAULT_PARSER = TemporalParser()


def _clean(
    value: str | None,
) -> str | None:

    if value is None:
        return None

    value = " ".join(
        value.split()
    )

    return value or None


def _combine(
    day: date,
    moment: time | None,
    scan: TemporalScan,
) -> datetime:

    tzinfo = None

    if (
        moment is not None
        and scan.timezone is not None
        and scan.timezone.offset is not None
    ):
        tzinfo = timezone(
            scan.timezone.offset
        )

    return datetime.combine(
        day,
        moment or time(0, 0),
        tzinfo=tzinfo,
    )


def _distinct_times(
    scan: TemporalScan,
) -> list[time]:

    values: list[time] = []

    for match in scan.times:

        if match.value not in values:
            values.append(
                match.value
            )

    return values


# =========================================================
# Per kind
# =========================================================


def _absolute(
    scan: TemporalScan,
) -> dict:

    dates = scan.distinct_dates
    times = _distinct_times(scan)

    if not dates:
        return {
            "parsed_ok": False,
            "parse_issue": (
                "No calendar date was "
                "recognised in the expression."
            ),
        }

    if len(dates) > 1:
        return {
            "parsed_ok": False,
            "parse_issue": (
                "The expression states "
                f"{len(dates)} different dates; "
                "a single date was expected."
            ),
        }

    if len(times) > 1:
        return {
            "date": _combine(
                dates[0],
                None,
                scan,
            ),
            "parsed_ok": False,
            "parse_issue": (
                "The expression states several "
                "times of day for one date."
            ),
        }

    moment = (
        times[0]
        if times
        else None
    )

    return {
        "date": _combine(
            dates[0],
            moment,
            scan,
        ),
        "has_time": moment is not None,
        "parsed_ok": True,
    }


def _range(
    scan: TemporalScan,
) -> dict:

    dates = scan.distinct_dates
    times = _distinct_times(scan)

    start_time: time | None = None
    end_time: time | None = None

    if len(dates) == 2:

        start_day, end_day = dates

        if len(times) == 2:
            start_time, end_time = times

        elif times:
            return {
                "start_date": _combine(
                    start_day,
                    None,
                    scan,
                ),
                "end_date": _combine(
                    end_day,
                    None,
                    scan,
                ),
                "parsed_ok": False,
                "parse_issue": (
                    "The time(s) of day could "
                    "not be assigned to the range "
                    "start and end."
                ),
            }

    elif (
        len(dates) == 1
        and len(times) == 2
    ):

        start_day = end_day = dates[0]
        start_time, end_time = times

    else:

        return {
            "parsed_ok": False,
            "parse_issue": (
                "Expected a start and an end; "
                f"found {len(dates)} date(s) and "
                f"{len(times)} time(s)."
            ),
        }

    start = _combine(
        start_day,
        start_time,
        scan,
    )

    end = _combine(
        end_day,
        end_time,
        scan,
    )

    if (start_day, start_time or time(0)) > (
        end_day,
        end_time or time(0),
    ):
        return {
            "start_date": start,
            "end_date": end,
            "has_time": start_time is not None,
            "end_has_time": end_time is not None,
            "parsed_ok": False,
            "parse_issue": (
                "The range starts after it ends."
            ),
        }

    return {
        "start_date": start,
        "end_date": end,
        "has_time": start_time is not None,
        "end_has_time": end_time is not None,
        "parsed_ok": True,
    }


def _relative(
    raw: RawTenderDeadline,
    expression: str,
) -> dict:

    value = raw.offset_value
    unit = raw.offset_unit
    direction = raw.offset_direction

    issue = None

    # A structured offset is only kept when it is
    # complete and consistent with the source.
    if value is None or unit is None:
        value = unit = direction = None

    elif value < 0:
        value = unit = direction = None
        issue = "Negative offset value ignored."

    else:

        numbers = {
            int(number)
            for number in re.findall(
                r"\d+",
                expression,
            )
        }

        # Numbers written as words cannot be checked
        # digit-for-digit; only reject a value that
        # contradicts the digits actually present.
        if numbers and value not in numbers:
            value = unit = direction = None
            issue = (
                "The offset value does not "
                "appear in the source expression."
            )

    return {
        "relative_expression": expression,
        "relative_to": _clean(
            raw.relative_to
        ),
        "offset_value": value,
        "offset_unit": unit,
        "offset_direction": direction,
        # A relative deadline is fully represented by
        # its source expression and reference event.
        "parsed_ok": True,
        "parse_issue": issue,
    }


# =========================================================
# Public API
# =========================================================


def normalize_deadline(
    raw: RawTenderDeadline,
    *,
    expression: str,
    source: SourceReference,
    parser: TemporalParser | None = None,
) -> TenderDeadline | None:
    """
    Build a TenderDeadline from LLM output.

    expression:
        The temporal expression exactly as it appears in
        the source (already grounded by the caller).

    source:
        Grounded provenance of the evidence quote.

    Returns None only when there is nothing usable.
    """

    parser = parser or _DEFAULT_PARSER

    expression = (
        expression or ""
    ).strip()

    if not expression:
        return None

    if not source.quote.strip():
        return None

    title = (
        _clean(raw.title)
        or expression
    )

    if raw.temporal_kind == "relative":

        details = _relative(
            raw,
            expression,
        )

    else:

        scan = parser.scan(
            expression
        )

        details = (
            _absolute(scan)
            if raw.temporal_kind == "absolute"
            else _range(scan)
        )

        if scan.timezone is not None:
            details["timezone"] = (
                scan.timezone.label
            )

    return TenderDeadline(
        title=title,
        deadline_type=raw.deadline_type,
        temporal_kind=raw.temporal_kind,
        raw_temporal_expression=expression,
        source_quote=source.quote,
        page=source.page,
        block_ids=list(
            source.block_ids
        ),
        sources=[
            source
        ],
        **details,
    )
