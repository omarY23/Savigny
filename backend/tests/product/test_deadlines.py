# tests/product/test_deadlines.py

"""
Live deadline extraction against data/sample_tender.pdf.

Requires a running Ollama with the configured models.
Run from the backend directory:

    python -m tests.product.test_deadlines

Deterministic unit tests live in test_temporal.py and
test_deadline_pipeline.py. This module defines no pytest
tests so collecting it never calls an LLM.
"""

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product.grounding import (
    contains,
)

from app.product.extraction.deadlines import (
    DeadlineExtractor,
)

from app.product.deduplication.deadlines import (
    DeadlineDeduplicator,
)


def _describe(deadline) -> None:

    print(
        f"  {deadline.temporal_kind}"
        f" | {deadline.deadline_type}"
        f" | {deadline.title}"
    )

    print(
        "    raw:",
        deadline.raw_temporal_expression,
    )

    if deadline.date:
        print(
            "    date:",
            deadline.date,
            "(time)"
            if deadline.has_time
            else "(date only)",
        )

    if deadline.start_date:
        print(
            "    start:",
            deadline.start_date,
        )

    if deadline.end_date:
        print(
            "    end:",
            deadline.end_date,
        )

    if deadline.timezone:
        print(
            "    timezone:",
            deadline.timezone,
        )

    if deadline.offset_value is not None:
        print(
            "    offset:",
            deadline.offset_value,
            deadline.offset_unit,
            deadline.offset_direction,
        )

    if deadline.relative_to:
        print(
            "    relative to:",
            deadline.relative_to,
        )

    print(
        "    parsed:",
        deadline.parsed_ok,
    )

    if deadline.parse_issue:
        print(
            "    issue:",
            deadline.parse_issue,
        )

    for source in deadline.sources:
        print(
            f"    evidence (p. {source.page}):",
            source.quote,
        )


def main() -> None:

    parser = DocumentParser(
        use_cache=True
    )

    document = parser.parse(
        "data/sample_tender.pdf"
    )

    chunks = StructuralChunker().chunk(
        document
    )

    llm = LLMRouter().fast(
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        )
    )

    extractor = DeadlineExtractor(
        llm=llm
    )

    deadlines = []

    for index, chunk in enumerate(
        chunks,
        start=1,
    ):

        extracted = extractor.extract(
            chunk
        )

        if extracted:

            print(
                f"\nChunk {index}: "
                f"{len(extracted)} deadlines"
            )

            for deadline in extracted:
                _describe(deadline)

        # Grounding guarantees: verbatim expression and
        # quote, both present in the source chunk.
        for deadline in extracted:

            assert contains(
                deadline.raw_temporal_expression,
                chunk.text,
            )

            assert contains(
                deadline.source_quote,
                chunk.text,
            )

            assert deadline.sources

            assert all(
                source.page in chunk.pages
                for source in deadline.sources
            )

        deadlines.extend(
            extracted
        )

    print(
        "\nRAW DEADLINES:",
        len(deadlines),
    )

    deadlines = (
        DeadlineDeduplicator()
        .deduplicate(
            deadlines
        )
    )

    print(
        "UNIQUE DEADLINES:",
        len(deadlines),
    )

    print(
        "\n--- UNIQUE ---"
    )

    for deadline in deadlines:
        _describe(deadline)

    unparsed = [
        deadline
        for deadline in deadlines
        if not deadline.parsed_ok
    ]

    print(
        "\nNEEDS REVIEW:",
        len(unparsed),
    )

    assert deadlines

    assert all(
        deadline.raw_temporal_expression
        and deadline.source_quote
        for deadline in deadlines
    )

    print(
        "\nDEADLINE EXTRACTION OK"
    )


if __name__ == "__main__":
    main()
