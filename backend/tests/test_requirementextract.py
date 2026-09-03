from concurrent.futures import (
    ThreadPoolExecutor,
    as_completed,
)
from pathlib import Path
from uuid import uuid4
import time

from app.models.document import (
    ParsedDocument,
)
from app.parsing.chunker import (
    SimpleChunker,
)
from app.extraction.requirements import (
    RequirementExtractor,
)


# ------------------------------------------------
# Load cached Docling output
# ------------------------------------------------

text = Path(
    "data/sample_tender_parsed.md"
).read_text(
    encoding="utf-8"
)


document = ParsedDocument(
    id=str(uuid4()),
    filename="sample_tender.pdf",
    text=text,
)


# ------------------------------------------------
# Chunk document
# ------------------------------------------------

chunker = SimpleChunker(
    max_chars=2500
)

chunks = chunker.chunk(
    document
)


print(
    f"Total chunks: {len(chunks)}"
)


# ------------------------------------------------
# Requirement extractor
# ------------------------------------------------

extractor = RequirementExtractor()


# Start conservatively.
#
# Test:
# 1
# 2
# 3
#
# and compare TOTAL EXTRACTION TIME.
#
TEST_CHUNKS = chunks[:3]
MAX_CONCURRENCY = 1


def process_chunk(
    index,
    chunk,
):

    start = time.perf_counter()

    extracted = extractor.extract(
        chunk
    )

    elapsed = (
        time.perf_counter()
        - start
    )

    print(
        f"[chunk {index}] "
        f"{len(extracted)} requirements "
        f"in {elapsed:.2f}s"
    )

    return (
        index,
        extracted,
        elapsed,
    )


# ------------------------------------------------
# Concurrent extraction
# ------------------------------------------------

overall_start = (
    time.perf_counter()
)


results_by_chunk = {}


with ThreadPoolExecutor(
    max_workers=MAX_CONCURRENCY
) as executor:

    futures = {
        executor.submit(
            process_chunk,
            index,
            chunk,
        ): index

        for index, chunk in enumerate(
            TEST_CHUNKS,
            start=1,
        )
    }


    for future in as_completed(
        futures
    ):

        index = futures[
            future
        ]

        try:

            (
                chunk_index,
                extracted,
                elapsed,
            ) = future.result()

            results_by_chunk[
                chunk_index
            ] = extracted

        except Exception as error:

            print(
                f"\n[chunk {index}] FAILED"
            )

            print(
                repr(error)
            )


# ------------------------------------------------
# Restore original document order
# ------------------------------------------------

requirements = []


for index in sorted(
    results_by_chunk
):

    requirements.extend(
        results_by_chunk[index]
    )


# ------------------------------------------------
# Final statistics
# ------------------------------------------------

total_elapsed = (
    time.perf_counter()
    - overall_start
)


print(
    "\n"
    + "=" * 60
)

print(
    f"TOTAL REQUIREMENTS: "
    f"{len(requirements)}"
)

print(
    f"TOTAL EXTRACTION TIME: "
    f"{total_elapsed:.2f}s"
)

print(
    f"AVERAGE PER CHUNK: "
    f"{total_elapsed / len(chunks):.2f}s"
)

print(
    "=" * 60
)


# ------------------------------------------------
# Display requirements
# ------------------------------------------------

for requirement in requirements:

    print(
        requirement.requirement_type,
        "-",
        requirement.title,
    )