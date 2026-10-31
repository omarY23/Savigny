# app/product/normalization/temporal.py

"""
Deterministic date/time recognition for temporal
expressions copied verbatim from tender documents.

Design rules:

- No fuzzy parsing. Missing components are never filled
  in from "today" (dateutil's fuzzy mode does exactly
  that, which turns "within 12 hours" into the 12th of
  the current month).
- Language independent. Dates are recognised from their
  numeric structure, not from connecting words such as
  "to", "until" or "bis". Ranges are formed from the dates
  that are found, not by splitting on words.
- Month names are optional data supplied by the caller.
  The default is the month table that ships with dateutil
  (English); other languages can be added by passing
  `month_names` without changing this module.
- Time zones: explicit unambiguous standard/daylight labels use configured
  offsets. Ambiguous labels remain unresolved. No zone is inferred from
  the document language or location.
"""

import re
from dataclasses import dataclass, field
from datetime import date, time, timedelta

from dateutil.parser import parserinfo


MIN_YEAR = 1900
MAX_YEAR = 2200

_DASH = "[-‐‑‒–—]"

# Recognised time-zone labels. Only used to record the
# label printed next to a time; UTC-equivalent labels
# additionally yield an exact offset.
_UTC_LABELS = frozenset(
    {
        "UTC",
        "GMT",
        "Z",
    }
)

_ZONE_LABELS = frozenset(
    {
        "UTC",
        "GMT",
        "CET",
        "CEST",
        "MEZ",
        "MESZ",
        "EET",
        "EEST",
        "WET",
        "WEST",
        "BST",
        "EST",
        "EDT",
        "CST",
        "CDT",
        "MST",
        "MDT",
        "PST",
        "PDT",
    }
)


# =========================================================
# Results
# =========================================================


@dataclass(frozen=True)
class DateMatch:
    start: int

    end: int

    value: date


@dataclass(frozen=True)
class TimeMatch:
    start: int

    end: int

    value: time


@dataclass(frozen=True)
class TimezoneMatch:
    label: str

    # None when the label does not define an exact offset.
    offset: timedelta | None


@dataclass
class TemporalScan:
    dates: list[DateMatch] = field(
        default_factory=list
    )

    times: list[TimeMatch] = field(
        default_factory=list
    )

    timezone: TimezoneMatch | None = None

    @property
    def distinct_dates(
        self,
    ) -> list[date]:

        values: list[date] = []

        for match in self.dates:

            if match.value not in values:
                values.append(
                    match.value
                )

        return values


# =========================================================
# Helpers
# =========================================================


def _make_date(
    year: int,
    month: int,
    day: int,
) -> date | None:

    if not MIN_YEAR <= year <= MAX_YEAR:
        return None

    try:
        return date(
            year,
            month,
            day,
        )

    except ValueError:
        return None


def _mask(
    text: str,
    start: int,
    end: int,
) -> str:
    """
    Blank out a consumed span while keeping offsets.
    """

    return (
        text[:start]
        + " " * (end - start)
        + text[end:]
    )


def _default_month_names() -> dict[str, int]:

    names: dict[str, int] = {}

    for index, aliases in enumerate(
        parserinfo.MONTHS,
        start=1,
    ):

        for alias in aliases:
            names[
                alias.casefold()
            ] = index

    return names


# =========================================================
# Parser
# =========================================================


class TemporalParser:

    def __init__(
        self,
        *,
        dayfirst: bool = True,
        month_names: dict[str, int] | None = None,
        timezone_offsets: dict[str, timedelta] | None = None,
    ):
        """
        dayfirst:
            How to read ambiguous numeric dates such as
            03/04/2026 when both parts are <= 12.
            Unambiguous dates (e.g. 15/04/2026 or
            04/15/2026) are always read correctly.

        month_names:
            Optional extra month names (any language),
            mapping name -> month number. Merged with the
            default dateutil month table.
        """

        self.dayfirst = dayfirst
        # Interpret explicit unambiguous European standard/daylight labels
        # literally. Never infer a zone from a document's language or location.
        self.timezone_offsets = {label: timedelta(0) for label in _UTC_LABELS}
        self.timezone_offsets.update(CET=timedelta(hours=1), MEZ=timedelta(hours=1),
                                     CEST=timedelta(hours=2), MESZ=timedelta(hours=2))
        if timezone_offsets is not None:
            self.timezone_offsets.update(timezone_offsets)

        names = _default_month_names()

        for name, number in (
            month_names or {}
        ).items():

            if not 1 <= int(number) <= 12:
                raise ValueError(
                    f"Invalid month number for "
                    f"{name!r}: {number}"
                )

            names[
                name.casefold()
            ] = int(number)

        self.month_names = names

        self._compile()

    # -----------------------------------------------------
    # Patterns
    # -----------------------------------------------------

    def _compile(
        self,
    ) -> None:

        # Shared month/year ranges. The leading part must
        # carry its own separator ("03." / "03.11.") so
        # that numbering such as "Phase 3 - 01.03.2027"
        # or "4.2 - 06.11.2026" is never read as a range.

        # 03.-06.11.2026  /  3.–6.11.2026  /  3-6/11/2026
        self._range_shared_month = re.compile(
            rf"(?<![\d.])(\d{{1,2}})(?:\.\s*{_DASH}\s*"
            rf"(\d{{1,2}})(\.)|{_DASH}(\d{{1,2}})(/))"
            rf"(\d{{1,2}})(?:\3|\5)(\d{{4}})(?!\d)"
        )

        # 03.11.-06.11.2026  /  3/11-6/11/2026
        self._range_shared_year = re.compile(
            rf"(?<![\d.])(\d{{1,2}})([./])(\d{{1,2}})"
            rf"(?:\2\s*{_DASH}\s*|{_DASH})"
            rf"(\d{{1,2}})\2(\d{{1,2}})\2"
            rf"(\d{{4}})(?!\d)"
        )

        # 2026-10-15T12:00:00+02:00 (ISO 8601 date-time)
        self._iso_datetime = re.compile(
            r"(?<!\d)(\d{4})-(\d{2})-(\d{2})[T ]"
            r"(\d{2}):(\d{2})(?::(\d{2})(?:[.,]\d+)?)?"
            r"(Z|[+\-−]\d{2}(?::?\d{2})?)?(?![\d:])"
        )

        # 2026-10-15 (ISO 8601)
        self._iso = re.compile(
            r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})"
            r"(?!\d)"
        )

        # 2026/10/15  2026.10.15
        self._year_first = re.compile(
            r"(?<!\d)(\d{4})([./])(\d{1,2})\2"
            r"(\d{1,2})(?!\d)"
        )

        # 15.10.2026  15/10/2026  15-10-2026
        self._numeric = re.compile(
            r"(?<!\d)(\d{1,2})([./-])(\d{1,2})\2"
            r"(\d{4})(?!\d)"
        )

        months = "|".join(
            re.escape(name)
            for name in sorted(
                self.month_names,
                key=len,
                reverse=True,
            )
        )

        # 15 October 2026  /  15th Oct. 2026
        self._day_month_name = re.compile(
            rf"(?<!\d)(\d{{1,2}})[^\W\d_]{{0,2}}\.?"
            rf"\s*({months})(?![^\W\d_])\.?,?\s+"
            rf"(\d{{4}})(?!\d)",
            re.IGNORECASE,
        )

        # October 15, 2026
        self._month_name_day = re.compile(
            rf"(?<![^\W\d_])({months})(?![^\W\d_])"
            rf"\.?\s+(\d{{1,2}})[^\W\d_]{{0,2}}\.?,?"
            rf"\s+(\d{{4}})(?!\d)",
            re.IGNORECASE,
        )

        # 3 pm  /  3:30 p.m.
        self._time_ampm = re.compile(
            r"(?<![\d:.])(1[0-2]|0?[1-9])"
            r"(?:[:.]([0-5]\d))?\s*([ap])\.?\s?m\.?"
            r"(?![^\W\d_])",
            re.IGNORECASE,
        )

        # 12:00  12.00  12:00:30  12h00
        # A leading "+" marks a UTC offset, not a time.
        self._time_hm = re.compile(
            r"(?<![\d:.,+−])(?<![+−]\s)"
            r"([01]?\d|2[0-4])([:.h])"
            r"([0-5]\d)(?::([0-5]\d))?"
            r"(?!\d)(?![.,]\d)"
        )

        self._offset = re.compile(
            r"(?<![^\W\d_])(UTC|GMT)?\s*"
            r"([+\-−])\s?(\d{1,2})"
            r"(?::?([0-5]\d))?(?!\d)"
        )

        self._zone_label = re.compile(
            r"(?<![^\W\d_])("
            + "|".join(
                sorted(
                    _ZONE_LABELS,
                    key=len,
                    reverse=True,
                )
            )
            + r")(?![^\W\d_])"
        )

    # -----------------------------------------------------
    # Ambiguous numeric order
    # -----------------------------------------------------

    def _day_month(
        self,
        first: int,
        second: int,
    ) -> tuple[int, int]:

        if first > 12 >= second:
            return first, second

        if second > 12 >= first:
            return second, first

        if self.dayfirst:
            return first, second

        return second, first

    # -----------------------------------------------------
    # Dates
    # -----------------------------------------------------

    def _scan_dates(
        self,
        text: str,
    ) -> tuple[list[DateMatch], str]:

        found: list[DateMatch] = []

        masked = text

        # Ranges first: they contain sub-patterns that the
        # single-date patterns would otherwise consume
        # partially (e.g. only "06.11.2026").

        for match in list(
            self._range_shared_month.finditer(
                masked
            )
        ):

            second_group = (
                2
                if match.group(2)
                else 4
            )

            month = int(match.group(6))
            year = int(match.group(7))

            first = _make_date(
                year,
                month,
                int(match.group(1)),
            )

            second = _make_date(
                year,
                month,
                int(match.group(second_group)),
            )

            if (
                first
                and second
                and first < second
            ):

                found.append(
                    DateMatch(
                        match.start(1),
                        match.end(1),
                        first,
                    )
                )

                found.append(
                    DateMatch(
                        match.start(
                            second_group
                        ),
                        match.end(),
                        second,
                    )
                )

                masked = _mask(
                    masked,
                    match.start(),
                    match.end(),
                )

        for match in list(
            self._range_shared_year.finditer(
                masked
            )
        ):

            year = int(match.group(6))

            first = _make_date(
                year,
                int(match.group(3)),
                int(match.group(1)),
            )

            second = _make_date(
                year,
                int(match.group(5)),
                int(match.group(4)),
            )

            if (
                first
                and second
                and first < second
            ):

                found.append(
                    DateMatch(
                        match.start(1),
                        match.end(3),
                        first,
                    )
                )

                found.append(
                    DateMatch(
                        match.start(4),
                        match.end(),
                        second,
                    )
                )

                masked = _mask(
                    masked,
                    match.start(),
                    match.end(),
                )

        single_patterns = (
            (self._iso, "ymd"),
            (self._year_first, "y_md"),
            (self._numeric, "dmy"),
        )

        for pattern, layout in single_patterns:

            for match in list(
                pattern.finditer(masked)
            ):

                if layout == "ymd":
                    value = _make_date(
                        int(match.group(1)),
                        int(match.group(2)),
                        int(match.group(3)),
                    )

                elif layout == "y_md":
                    value = _make_date(
                        int(match.group(1)),
                        int(match.group(3)),
                        int(match.group(4)),
                    )

                else:
                    day, month = self._day_month(
                        int(match.group(1)),
                        int(match.group(3)),
                    )

                    value = _make_date(
                        int(match.group(4)),
                        month,
                        day,
                    )

                if value is None:
                    continue

                found.append(
                    DateMatch(
                        match.start(),
                        match.end(),
                        value,
                    )
                )

                masked = _mask(
                    masked,
                    match.start(),
                    match.end(),
                )

        for match in list(
            self._day_month_name.finditer(
                masked
            )
        ):

            value = _make_date(
                int(match.group(3)),
                self.month_names[
                    match.group(2).casefold()
                ],
                int(match.group(1)),
            )

            if value is None:
                continue

            found.append(
                DateMatch(
                    match.start(),
                    match.end(),
                    value,
                )
            )

            masked = _mask(
                masked,
                match.start(),
                match.end(),
            )

        for match in list(
            self._month_name_day.finditer(
                masked
            )
        ):

            value = _make_date(
                int(match.group(3)),
                self.month_names[
                    match.group(1).casefold()
                ],
                int(match.group(2)),
            )

            if value is None:
                continue

            found.append(
                DateMatch(
                    match.start(),
                    match.end(),
                    value,
                )
            )

            masked = _mask(
                masked,
                match.start(),
                match.end(),
            )

        found.sort(
            key=lambda item: item.start
        )

        return found, masked

    # -----------------------------------------------------
    # Times
    # -----------------------------------------------------

    def _scan_times(
        self,
        masked: str,
    ) -> tuple[list[TimeMatch], str]:

        found: list[TimeMatch] = []

        for match in list(
            self._time_ampm.finditer(
                masked
            )
        ):

            hour = int(match.group(1)) % 12

            if match.group(3).lower() == "p":
                hour += 12

            minute = int(
                match.group(2) or 0
            )

            found.append(
                TimeMatch(
                    match.start(),
                    match.end(),
                    time(hour, minute),
                )
            )

            masked = _mask(
                masked,
                match.start(),
                match.end(),
            )

        for match in list(
            self._time_hm.finditer(
                masked
            )
        ):

            hour = int(match.group(1))
            minute = int(match.group(3))
            second = int(
                match.group(4) or 0
            )

            if hour == 24:

                # "24:00" denotes the end of the day.
                if minute or second:
                    continue

                value = time(
                    23,
                    59,
                    59,
                )

            else:
                value = time(
                    hour,
                    minute,
                    second,
                )

            found.append(
                TimeMatch(
                    match.start(),
                    match.end(),
                    value,
                )
            )

            masked = _mask(
                masked,
                match.start(),
                match.end(),
            )

        found.sort(
            key=lambda item: item.start
        )

        return found, masked

    # -----------------------------------------------------
    # Time zone
    # -----------------------------------------------------

    def _scan_timezone(
        self,
        original: str,
        masked: str,
        times: list[TimeMatch],
    ) -> TimezoneMatch | None:

        time_ends = [
            item.end
            for item in times
        ]

        def follows_time(
            position: int,
        ) -> bool:

            # Only whitespace may separate the time from
            # the offset sign.
            return any(
                0 <= position - end <= 2
                and not original[
                    end:position
                ].strip()
                for end in time_ends
            )

        # Explicit numeric offset: "UTC+1", "+02:00".
        for match in self._offset.finditer(
            masked
        ):

            prefixed = bool(
                match.group(1)
            )

            if not (
                prefixed
                or follows_time(
                    match.start(2)
                )
            ):
                continue

            hours = int(match.group(3))
            minutes = int(
                match.group(4) or 0
            )

            if hours > 14 or minutes >= 60:
                continue

            sign = (
                1
                if match.group(2) == "+"
                else -1
            )

            label_start = (
                match.start(1)
                if prefixed
                else match.start(2)
            )

            return TimezoneMatch(
                label=(
                    original[
                        label_start:match.end()
                    ].strip()
                ),
                offset=sign * timedelta(
                    hours=hours,
                    minutes=minutes,
                ),
            )

        # "12:00Z"
        for end in time_ends:

            if (
                end < len(original)
                and original[end] == "Z"
                and (
                    end + 1 == len(original)
                    or not original[
                        end + 1
                    ].isalnum()
                )
            ):

                return TimezoneMatch(
                    label="Z",
                    offset=timedelta(0),
                )

        match = self._zone_label.search(
            masked
        )

        if match is None:
            return None

        label = match.group(1)

        return TimezoneMatch(
            label=label,
            offset=self.timezone_offsets.get(label),
        )

    # -----------------------------------------------------
    # Public API
    # -----------------------------------------------------

    def _scan_iso_datetimes(
        self,
        text: str,
    ) -> tuple[
        list[DateMatch],
        list[TimeMatch],
        TimezoneMatch | None,
        str,
    ]:

        dates: list[DateMatch] = []
        times: list[TimeMatch] = []
        zone: TimezoneMatch | None = None

        masked = text

        for match in list(
            self._iso_datetime.finditer(
                text
            )
        ):

            value = _make_date(
                int(match.group(1)),
                int(match.group(2)),
                int(match.group(3)),
            )

            hour = int(match.group(4))
            minute = int(match.group(5))
            second = int(
                match.group(6) or 0
            )

            if (
                value is None
                or hour > 23
                or minute > 59
                or second > 59
            ):
                continue

            dates.append(
                DateMatch(
                    match.start(1),
                    match.end(3),
                    value,
                )
            )

            times.append(
                TimeMatch(
                    match.start(4),
                    match.end(),
                    time(
                        hour,
                        minute,
                        second,
                    ),
                )
            )

            designator = match.group(7)

            if (
                designator
                and zone is None
            ):

                if designator == "Z":

                    zone = TimezoneMatch(
                        label="Z",
                        offset=timedelta(0),
                    )

                else:

                    digits = (
                        designator[1:]
                        .replace(":", "")
                    )

                    sign = (
                        1
                        if designator[0] == "+"
                        else -1
                    )

                    zone = TimezoneMatch(
                        label=designator,
                        offset=sign * timedelta(
                            hours=int(digits[:2]),
                            minutes=int(
                                digits[2:4]
                                or 0
                            ),
                        ),
                    )

            masked = _mask(
                masked,
                match.start(),
                match.end(),
            )

        return dates, times, zone, masked

    def scan(
        self,
        text: str,
    ) -> TemporalScan:

        if not text or not text.strip():
            return TemporalScan()

        (
            iso_dates,
            iso_times,
            iso_zone,
            masked,
        ) = self._scan_iso_datetimes(
            text
        )

        dates, masked = self._scan_dates(
            masked
        )

        times, masked = self._scan_times(
            masked
        )

        dates = sorted(
            iso_dates + dates,
            key=lambda item: item.start,
        )

        times = sorted(
            iso_times + times,
            key=lambda item: item.start,
        )

        timezone_match = (
            iso_zone
            or self._scan_timezone(
                text,
                masked,
                times,
            )
        )

        return TemporalScan(
            dates=dates,
            times=times,
            timezone=timezone_match,
        )
