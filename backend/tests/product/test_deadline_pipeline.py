# tests/product/test_deadline_pipeline.py

"""
Deterministic tests for deadline grounding, normalization
and deduplication. The LLM is replaced by canned output so
only our own logic is under test.
"""

from datetime import datetime, timedelta, timezone

from app.product.deduplication.deadlines import (
    DeadlineDeduplicator,
)
from app.product.extraction.deadlines import (
    DeadlineExtractor,
)
from app.product.models.deadlines import (
    DeadlineExtraction,
    RawTenderDeadline,
)
from app.product.normalization.temporal import (
    TemporalParser,
)
from tests.fakes import FakeLLM, make_chunk


CHUNK = make_chunk(
    [
        (1, "| Angebotsfrist | 15.10.2026, 12:00 Uhr CET |"),
        (1, "| Bindefrist | 31.01.2027 |"),
        (
            20,
            "| Geplanter Praesentationstermin | 03.-06.11.2026 |",
        ),
        (
            21,
            "R138 - MUSS: Angebote muessen spaetestens am "
            "15.10.2026 um 12:00 Uhr CET vollstaendig "
            "eingegangen sein.",
        ),
        (
            21,
            "R141 - MUSS: Der Bieter muss fuer eine moegliche "
            "Praesentation im Zeitraum 03.11.2026 bis "
            "06.11.2026 verfuegbar sein.",
        ),
        (
            22,
            "R014 - MUSS: Der Bieter muss innerhalb von 20 "
            "Werktagen nach Zuschlag einen detaillierten "
            "Projektplan vorlegen.",
        ),
        (
            22,
            "R004 - MUSS: Rueckfragen innerhalb von drei "
            "Werktagen beantworten.",
        ),
    ]
)


def _raw(**overrides) -> RawTenderDeadline:
    values = {
        "title": "Angebotsfrist",
        "deadline_type": "submission",
        "temporal_kind": "absolute",
        "raw_temporal_expression": "15.10.2026, 12:00 Uhr CET",
        "source_quote": "Angebotsfrist | 15.10.2026, 12:00 Uhr CET",
    }
    values.update(overrides)
    return RawTenderDeadline(**values)


def _extract(*raws):
    extractor = DeadlineExtractor(
        llm=FakeLLM(
            DeadlineExtraction(deadlines=list(raws))
        )
    )
    return extractor.extract(CHUNK)


# ---------- grounding ----------


def test_absolute_date_time_is_parsed_and_grounded() -> None:
    [deadline] = _extract(_raw())

    assert deadline.parsed_ok
    assert deadline.date == datetime(2026, 10, 15, 12, 0, tzinfo=timezone(timedelta(hours=1)))
    assert deadline.has_time is True
    assert deadline.timezone == "CET"
    # Explicit CET supplies its standard UTC offset.
    assert deadline.date.utcoffset() == timedelta(hours=1)

    assert deadline.page == 1
    assert deadline.block_ids == ["p1-b1"]
    assert deadline.sources[0].document_id == "doc-1"
    assert deadline.source_quote == (
        "Angebotsfrist | 15.10.2026, 12:00 Uhr CET"
    )


def test_page_comes_from_quote_not_first_chunk_page() -> None:
    [deadline] = _extract(
        _raw(
            raw_temporal_expression="15.10.2026 um 12:00 Uhr CET",
            source_quote=(
                "Angebote muessen spaetestens am 15.10.2026 "
                "um 12:00 Uhr CET vollstaendig eingegangen sein."
            ),
        )
    )

    assert deadline.page == 21
    assert deadline.block_ids == ["p21-b4"]


def test_expression_not_in_source_is_rejected() -> None:
    # Model "helpfully" converted the date: never parse it.
    assert _extract(
        _raw(raw_temporal_expression="2026-10-15 12:00")
    ) == []


def test_quote_is_rebuilt_when_model_quote_is_wrong() -> None:
    [deadline] = _extract(
        _raw(
            raw_temporal_expression="31.01.2027",
            title="Bindefrist",
            deadline_type="bid_validity",
            source_quote="this text does not exist",
        )
    )

    assert deadline.source_quote == "| Bindefrist | 31.01.2027 |"
    assert deadline.page == 1
    assert deadline.date == datetime(2027, 1, 31)
    assert deadline.has_time is False


def test_expression_is_taken_from_inside_the_quote() -> None:
    # "15.10.2026" occurs in the table and in R138; the
    # quote decides which occurrence is meant.
    [deadline] = _extract(
        _raw(
            raw_temporal_expression="15.10.2026",
            source_quote=(
                "R138 - MUSS: Angebote muessen spaetestens am "
                "15.10.2026"
            ),
        )
    )

    assert deadline.page == 21


def test_source_text_is_used_verbatim() -> None:
    [deadline] = _extract(
        _raw(
            raw_temporal_expression="15.10.2026,   12:00 UHR cet",
        )
    )

    assert deadline.raw_temporal_expression == (
        "15.10.2026, 12:00 Uhr CET"
    )


# ---------- ranges ----------


def test_shared_month_range() -> None:
    [deadline] = _extract(
        _raw(
            title="Praesentationstermin",
            deadline_type="presentation",
            temporal_kind="range",
            raw_temporal_expression="03.-06.11.2026",
            source_quote="Geplanter Praesentationstermin | 03.-06.11.2026",
        )
    )

    assert deadline.parsed_ok
    assert deadline.start_date == datetime(2026, 11, 3)
    assert deadline.end_date == datetime(2026, 11, 6)
    assert deadline.page == 20


def test_range_with_non_english_connector() -> None:
    [deadline] = _extract(
        _raw(
            title="Praesentation",
            deadline_type="presentation",
            temporal_kind="range",
            raw_temporal_expression="03.11.2026 bis 06.11.2026",
            source_quote="im Zeitraum 03.11.2026 bis 06.11.2026",
        )
    )

    assert deadline.parsed_ok
    assert deadline.start_date == datetime(2026, 11, 3)
    assert deadline.end_date == datetime(2026, 11, 6)


# ---------- relative ----------


def test_relative_deadline_keeps_structure() -> None:
    [deadline] = _extract(
        _raw(
            title="Projektplan",
            deadline_type="delivery",
            temporal_kind="relative",
            raw_temporal_expression="innerhalb von 20 Werktagen nach Zuschlag",
            relative_to="Zuschlag",
            offset_value=20,
            offset_unit="business_days",
            offset_direction="after",
            source_quote="Der Bieter muss innerhalb von 20 Werktagen",
        )
    )

    assert deadline.parsed_ok
    assert deadline.date is None
    assert deadline.offset_value == 20
    assert deadline.offset_unit == "business_days"
    assert deadline.offset_direction == "after"
    assert deadline.relative_to == "Zuschlag"
    assert deadline.page == 22


def test_relative_offset_contradicting_source_digits_is_dropped() -> None:
    [deadline] = _extract(
        _raw(
            deadline_type="delivery",
            temporal_kind="relative",
            raw_temporal_expression="innerhalb von 20 Werktagen nach Zuschlag",
            offset_value=30,
            offset_unit="days",
            offset_direction="after",
            source_quote="innerhalb von 20 Werktagen nach Zuschlag",
        )
    )

    assert deadline.offset_value is None
    assert deadline.offset_unit is None
    assert "does not appear" in deadline.parse_issue


def test_relative_offset_written_in_words_is_kept() -> None:
    [deadline] = _extract(
        _raw(
            deadline_type="service_level",
            temporal_kind="relative",
            raw_temporal_expression="innerhalb von drei Werktagen",
            offset_value=3,
            offset_unit="business_days",
            offset_direction="after",
            source_quote="Rueckfragen innerhalb von drei Werktagen beantworten.",
        )
    )

    assert deadline.offset_value == 3


# ---------- no guessing ----------


def test_relative_text_misclassified_as_absolute_is_not_dated() -> None:
    # fuzzy parsing would have produced "the 20th of the
    # current month" here.
    [deadline] = _extract(
        _raw(
            temporal_kind="absolute",
            raw_temporal_expression="innerhalb von 20 Werktagen",
            source_quote="innerhalb von 20 Werktagen",
        )
    )

    assert deadline.parsed_ok is False
    assert deadline.date is None
    assert deadline.parse_issue


def test_range_labelled_absolute_is_flagged_not_truncated() -> None:
    [deadline] = _extract(
        _raw(
            temporal_kind="absolute",
            raw_temporal_expression="03.-06.11.2026",
            source_quote="03.-06.11.2026",
        )
    )

    assert deadline.parsed_ok is False
    assert deadline.date is None
    assert "2 different dates" in deadline.parse_issue


def test_explicit_offset_produces_aware_datetime() -> None:
    chunk = make_chunk(
        [(3, "Submission deadline: 2026-10-15T12:00:00+02:00.")]
    )
    extractor = DeadlineExtractor(
        llm=FakeLLM(
            DeadlineExtraction(
                deadlines=[
                    _raw(
                        raw_temporal_expression="2026-10-15T12:00:00+02:00",
                        source_quote="Submission deadline: 2026-10-15T12:00:00+02:00",
                    )
                ]
            )
        )
    )

    [deadline] = extractor.extract(chunk)

    assert deadline.date == datetime(
        2026, 10, 15, 12, 0,
        tzinfo=timezone(timedelta(hours=2)),
    )


def test_configured_month_names() -> None:
    chunk = make_chunk([(1, "Angebotsfrist: 15. Oktober 2026")])
    extractor = DeadlineExtractor(
        llm=FakeLLM(
            DeadlineExtraction(
                deadlines=[
                    _raw(
                        raw_temporal_expression="15. Oktober 2026",
                        source_quote="Angebotsfrist: 15. Oktober 2026",
                    )
                ]
            )
        ),
        temporal_parser=TemporalParser(
            month_names={"oktober": 10}
        ),
    )

    [deadline] = extractor.extract(chunk)

    assert deadline.date == datetime(2026, 10, 15)


def test_prompt_contains_source_text_and_no_format_leftovers() -> None:
    llm = FakeLLM(DeadlineExtraction())
    DeadlineExtractor(llm=llm).extract(CHUNK)

    prompt = llm.calls[0]["prompt"]

    assert "R138 - MUSS" in prompt
    assert '{"deadlines": []}' in prompt


# ---------- deduplication ----------


def _dedupe(*raws):
    return DeadlineDeduplicator().deduplicate(_extract(*raws))


def test_repeated_deadline_is_merged_with_all_sources() -> None:
    table = _raw()
    clause = _raw(
        title="Eingang der Angebote",
        raw_temporal_expression="15.10.2026 um 12:00 Uhr CET",
        source_quote="Angebote muessen spaetestens am 15.10.2026 um 12:00 Uhr CET",
    )

    [merged] = _dedupe(table, clause)

    assert [source.page for source in merged.sources] == [1, 21]
    assert merged.block_ids == ["p1-b1", "p21-b4"]
    assert merged.title == "Angebotsfrist"


def test_date_only_mention_merges_and_keeps_the_time() -> None:
    date_only = _raw(
        raw_temporal_expression="15.10.2026",
        source_quote="Angebote muessen spaetestens am 15.10.2026",
    )
    with_time = _raw()

    [merged] = _dedupe(date_only, with_time)

    assert merged.has_time is True
    assert merged.date == datetime(2026, 10, 15, 12, 0, tzinfo=timezone(timedelta(hours=1)))
    assert len(merged.sources) == 2


def test_different_times_are_not_merged() -> None:
    chunk = make_chunk(
        [(1, "Slot A: 15.10.2026 09:00. Slot B: 15.10.2026 14:00.")]
    )
    raws = [
        _raw(
            deadline_type="presentation",
            raw_temporal_expression=expression,
            source_quote=expression,
        )
        for expression in ("15.10.2026 09:00", "15.10.2026 14:00")
    ]
    deadlines = DeadlineExtractor(
        llm=FakeLLM(DeadlineExtraction(deadlines=raws))
    ).extract(chunk)

    assert len(
        DeadlineDeduplicator().deduplicate(deadlines)
    ) == 2


def test_unparsed_deadlines_are_never_collapsed() -> None:
    first = _raw(
        temporal_kind="absolute",
        raw_temporal_expression="innerhalb von 20 Werktagen",
        source_quote="innerhalb von 20 Werktagen",
    )
    second = _raw(
        temporal_kind="absolute",
        raw_temporal_expression="innerhalb von drei Werktagen",
        source_quote="innerhalb von drei Werktagen",
    )

    deadlines = _dedupe(first, second)

    assert len(deadlines) == 2
    assert all(not item.parsed_ok for item in deadlines)


def test_distinct_deliverables_on_same_day_stay_separate() -> None:
    chunk = make_chunk(
        [
            (1, "Projektplan bis 01.03.2027."),
            (2, "Sicherheitskonzept bis 01.03.2027."),
        ]
    )
    raws = [
        _raw(
            title="Projektplan",
            deadline_type="delivery",
            raw_temporal_expression="01.03.2027",
            source_quote="Projektplan bis 01.03.2027.",
        ),
        _raw(
            title="Sicherheitskonzept",
            deadline_type="delivery",
            raw_temporal_expression="01.03.2027",
            source_quote="Sicherheitskonzept bis 01.03.2027.",
        ),
    ]
    deadlines = DeadlineExtractor(
        llm=FakeLLM(DeadlineExtraction(deadlines=raws))
    ).extract(chunk)

    assert [item.page for item in deadlines] == [1, 2]
    assert len(
        DeadlineDeduplicator().deduplicate(deadlines)
    ) == 2


def test_ranges_merge_across_notations() -> None:
    table = _raw(
        deadline_type="presentation",
        temporal_kind="range",
        raw_temporal_expression="03.-06.11.2026",
        source_quote="Praesentationstermin | 03.-06.11.2026",
    )
    clause = _raw(
        deadline_type="presentation",
        temporal_kind="range",
        raw_temporal_expression="03.11.2026 bis 06.11.2026",
        source_quote="im Zeitraum 03.11.2026 bis 06.11.2026",
    )

    [merged] = _dedupe(table, clause)

    assert [source.page for source in merged.sources] == [20, 21]


def test_relative_duplicates_merge_on_structure() -> None:
    first = _raw(
        deadline_type="delivery",
        temporal_kind="relative",
        raw_temporal_expression="innerhalb von 20 Werktagen nach Zuschlag",
        relative_to="Zuschlag",
        offset_value=20,
        offset_unit="business_days",
        offset_direction="after",
        source_quote="innerhalb von 20 Werktagen nach Zuschlag",
    )

    deadlines = _dedupe(first, first)

    assert len(deadlines) == 1
    # Same statement twice: one source, not two.
    assert len(deadlines[0].sources) == 1


def test_deduplication_does_not_mutate_inputs() -> None:
    extracted = _extract(
        _raw(),
        _raw(
            raw_temporal_expression="15.10.2026 um 12:00 Uhr CET",
            source_quote="Angebote muessen spaetestens am 15.10.2026",
        ),
    )

    DeadlineDeduplicator().deduplicate(extracted)

    assert len(extracted[0].sources) == 1
