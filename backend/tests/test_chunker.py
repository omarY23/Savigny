from pathlib import Path
from uuid import uuid4

from app.models.document import ParsedDocument
from app.parsing.chunker import SimpleChunker


text = Path("data/parsed_sample.md").read_text(
    encoding="utf-8"
)

doc = ParsedDocument(
    id=str(uuid4()),
    filename="sample.pdf",
    text=text,
)

chunker = SimpleChunker()

chunks = chunker.chunk(doc)

print("Chunks:", len(chunks))

for chunk in chunks[:3]:
    print(chunk.text[:500])