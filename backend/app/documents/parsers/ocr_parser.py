# app/documents/parsers/ocr_parser.py

from pathlib import Path

from app.documents.models import (
    ParsedDocument,
)
from app.documents.parsers.docling_parser import (
    DoclingParser,
)


class OCRParser:
    """
    OCR-oriented fallback.

    Currently delegates to Docling, which is our
    document-processing fallback.

    The class exists separately so a dedicated OCR
    implementation can later be introduced without
    affecting DocumentParser or product code.
    """

    parser_name = "ocr"

    def __init__(
        self,
    ):

        self._fallback = (
            DoclingParser()
        )

    def parse(
        self,
        path: str | Path,
        *,
        file_hash: str | None = None,
    ) -> ParsedDocument:

        document = (
            self._fallback.parse(
                path,
                file_hash=file_hash,
            )
        )

        document.metadata[
            "parser"
        ] = self.parser_name

        document.metadata[
            "ocr_backend"
        ] = "docling"

        return document