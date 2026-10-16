# tests/product/test_temporal.py

from datetime import date, time, timedelta

import pytest

from app.product.normalization.temporal import (
    TemporalParser,
)


@pytest.fixture
def parser() -> TemporalParser:
    return TemporalParser()


def _dates(parser, text):
    return [
        match.value
        for match in parser.scan(text).dates
    ]


def _times(parser, text):
    return [
        match.value
        for match in parser.scan(text).times
    ]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("15.10.2026", [date(2026, 10, 15)]),
        ("2026-10-15", [date(2026, 10, 15)]),
        ("2026/10/15", [date(2026, 10, 15)]),
        ("15/04/2026", [date(2026, 4, 15)]),
        # Unambiguous month-first
        ("04/15/2026", [date(2026, 4, 15)]),
        ("1.2.2027", [date(2027, 2, 1)]),
        ("October 15, 2026", [date(2026, 10, 15)]),
        ("15 Oct. 2026", [date(2026, 10, 15)]),
    ],
)
def test_single_dates(parser, text, expected) -> None:
    assert _dates(parser, text) == expected


@pytest.mark.parametrize(
    "text",
    [
        # Connecting word is irrelevant: any language.
        "03.11.2026 bis 06.11.2026",
        "03.11.2026 to 06.11.2026",
        "03.11.2026 au 06.11.2026",
        "03.11.2026 - 06.11.2026",
        "03.11.2026–06.11.2026",
        # Shared month and year
        "03.-06.11.2026",
        "3.–6.11.2026",
        "03.11.-06.11.2026",
    ],
)
def test_ranges_are_language_independent(parser, text) -> None:
    assert _dates(parser, text) == [
        date(2026, 11, 3),
        date(2026, 11, 6),
    ]


@pytest.mark.parametrize(
    "text",
    [
        "Phase 3 - 01.03.2027",
        "4.2 - 06.11.2026",
    ],
)
def test_numbering_is_not_a_range(parser, text) -> None:
    assert len(_dates(parser, text)) == 1


@pytest.mark.parametrize(
    "text",
    [
        "innerhalb von 12 Stunden",
        "within 30 days after award",
        "section 3.2.1",
        # Section-like numbers must never become dates
        "7.1.12",
        # Out of range / invalid
        "31.02.2026",
    ],
)
def test_no_date_is_invented(parser, text) -> None:
    assert _dates(parser, text) == []


def test_date_time_and_zone_label(parser) -> None:
    scan = parser.scan(
        "15.10.2026, 12:00 Uhr CET"
    )

    assert scan.distinct_dates == [
        date(2026, 10, 15)
    ]
    assert _times(
        parser,
        "15.10.2026, 12:00 Uhr CET",
    ) == [time(12, 0)]

    # Abbreviation is recorded, but not turned into a
    # fixed offset (CET is often used for local time).
    assert scan.timezone.label == "CET"
    assert scan.timezone.offset is None


@pytest.mark.parametrize(
    "text, offset",
    [
        ("2026-10-15T12:00:00+02:00", timedelta(hours=2)),
        ("2026-10-15 09:30Z", timedelta(0)),
        ("15.10.2026 12:00 +02:00", timedelta(hours=2)),
        ("12:00 UTC+1, 15.10.2026", timedelta(hours=1)),
        ("15.10.2026 12:00 UTC", timedelta(0)),
    ],
)
def test_explicit_offsets(parser, text, offset) -> None:
    scan = parser.scan(text)

    assert scan.distinct_dates == [
        date(2026, 10, 15)
    ]
    assert len(scan.times) == 1
    assert scan.timezone.offset == offset


def test_time_formats(parser) -> None:
    assert _times(parser, "3 pm") == [time(15, 0)]
    assert _times(parser, "3:30 p.m.") == [time(15, 30)]
    assert _times(parser, "12.00 Uhr") == [time(12, 0)]
    assert _times(parser, "12h00") == [time(12, 0)]
    assert _times(parser, "24:00") == [time(23, 59, 59)]
    assert _times(parser, "09:00-12:00") == [
        time(9, 0),
        time(12, 0),
    ]


def test_dates_are_not_read_as_times(parser) -> None:
    assert _times(parser, "15.10.2026") == []


def test_ambiguous_order_respects_dayfirst() -> None:
    assert _dates(
        TemporalParser(dayfirst=True),
        "03/04/2026",
    ) == [date(2026, 4, 3)]

    assert _dates(
        TemporalParser(dayfirst=False),
        "03/04/2026",
    ) == [date(2026, 3, 4)]


def test_extra_month_names_are_configurable() -> None:
    parser = TemporalParser(
        month_names={"oktober": 10},
    )

    assert _dates(
        parser,
        "15. Oktober 2026",
    ) == [date(2026, 10, 15)]


def test_invalid_month_name_config_is_rejected() -> None:
    with pytest.raises(ValueError):
        TemporalParser(month_names={"x": 13})
