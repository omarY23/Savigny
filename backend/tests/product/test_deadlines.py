# tests/product/test_deadlines.py

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product.extraction.deadlines import (
    DeadlineExtractor,
)

from app.product.deduplication.deadlines import (
    DeadlineDeduplicator,
)


# =========================================================
# Setup
# =========================================================

parser = DocumentParser(
    use_cache=True
)

document = parser.parse(
    "data/sample_tender.pdf"
)

chunker = StructuralChunker()

chunks = chunker.chunk(
    document
)

router = LLMRouter()

llm = router.fast(
    sensitivity=(
        DataSensitivity.CONFIDENTIAL
    )
)

extractor = DeadlineExtractor(
    llm=llm
)

deduplicator = (
    DeadlineDeduplicator()
)


# =========================================================
# Extraction
# =========================================================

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

            print(
                f"  "
                f"{deadline.temporal_kind}"
                f" | "
                f"{deadline.deadline_type}"
                f" | "
                f"{deadline.title}"
            )

            print(
                "    raw:",
                deadline
                .raw_temporal_expression,
            )

            if deadline.date:

                print(
                    "    date:",
                    deadline.date,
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

            if deadline.relative_expression:

                print(
                    "    relative:",
                    deadline
                    .relative_expression,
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

            print(
                "    evidence:",
                deadline.source_quote,
            )

    deadlines.extend(
        extracted
    )


print(
    "\nRAW DEADLINES:",
    len(deadlines),
)


# =========================================================
# Deduplication
# =========================================================

deadlines = (
    deduplicator.deduplicate(
        deadlines
    )
)

print(
    "UNIQUE DEADLINES:",
    len(deadlines),
)


# =========================================================
# Sanity checks
# =========================================================

assert (
    len(deadlines)
    > 0
)

assert all(
    deadline.raw_temporal_expression
    for deadline in deadlines
)

assert all(
    deadline.source_quote
    for deadline in deadlines
)

print(
    "\nDEADLINE EXTRACTION OK"
)