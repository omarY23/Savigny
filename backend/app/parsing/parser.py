from pathlib import Path
from uuid import uuid4

from docling.document_converter import DocumentConverter

from app.models.document import ParsedDocument


class DocumentParser:

    def __init__(self):
        self.converter = DocumentConverter()

    def parse(
        self,
        file_path: Path,
    ) -> ParsedDocument:

        result = self.converter.convert(
            file_path
        )

        document = result.document

        markdown = (
            document.export_to_markdown()
        )

        return ParsedDocument(
            id=str(uuid4()),
            filename=file_path.name,
            text=markdown,
        )