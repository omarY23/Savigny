from pathlib import Path
from uuid import uuid4

from app.models.document import ParsedDocument
from app.parsing.chunker import SimpleChunker
from app.extraction.deadlines import DeadlineExtractor
from app.extraction.deadline_deduplicator import (
    DeadlineDeduplicator,
)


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

chunker = SimpleChunker(
    max_chars=2500,
    overlap_chars=300,
)

extractor = DeadlineExtractor()
deduplicator = DeadlineDeduplicator()

chunks = chunker.chunk(document)

print(f"Total chunks: {len(chunks)}")

deadlines = []

for i, chunk in enumerate(chunks, start=1):

    extracted = extractor.extract(chunk)

    if extracted:
        print(f"\nChunk {i}: {len(extracted)} deadlines")
        for d in extracted:
            print(
                f" {d.temporal_kind} | {d.deadline_type} | {d.title} | "
                f"date={d.date} range=({d.start_date}, {d.end_date}) "
                f"| parsed_ok={d.parsed_ok} | raw='{d.raw_temporal_expression}'"
            )
    else:
        preview = chunk.text[:120].replace("\n", " ")
        print(f"\nChunk {i}: 0 deadlines (preview: '{preview}...')")

    deadlines.extend(extracted)


print(f"\nRAW DEADLINES: {len(deadlines)}")

deadlines = deduplicator.deduplicate(deadlines)

print(f"UNIQUE DEADLINES: {len(deadlines)}")

for deadline in deadlines:
    print(
        f"{deadline.temporal_kind} | {deadline.deadline_type} | {deadline.title} | "
        f"date={deadline.date} range=({deadline.start_date}, {deadline.end_date}) "
        f"| parsed_ok={deadline.parsed_ok} | raw='{deadline.raw_temporal_expression}'"
    )