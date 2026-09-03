from pathlib import Path

from app.parsing.parser import DocumentParser


parser = DocumentParser()

doc = parser.parse(
    Path("data/sample_tender.pdf")
)

Path(
    "data/sample_tender_parsed.md"
).write_text(
    doc.text,
    encoding="utf-8",
)

print("Saved parsed tender.")
print("Characters:", len(doc.text))