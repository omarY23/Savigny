from pathlib import Path

from app.parsing.parser import DocumentParser


parser = DocumentParser()

doc = parser.parse(
    Path("../data/sample.pdf")
)

print("\n--- FILENAME ---")
print(doc.filename)

print("\n--- DOCUMENT ID ---")
print(doc.id)

print("\n--- FIRST 2000 CHARACTERS ---")
print(doc.text[:2000])

print("\n--- TOTAL CHARACTERS ---")
print(len(doc.text))