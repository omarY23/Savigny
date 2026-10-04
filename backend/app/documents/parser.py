# app/documents/parser.py

from pathlib import Path

from app.core.config import settings

from app.documents.cache import (
    DocumentCache,
)
from app.documents.inspector import (
    DocumentInspection,
    DocumentInspector,
)
from app.documents.models import (
    ParsedDocument,
)
from app.documents.parsers import (
    DoclingParser,
    OCRParser,
    PyMuPDFParser,
)


class DocumentParser:
    """
    Public document parsing facade.

    Selection strategy:

    good native text
        -> PyMuPDF

    mostly scanned
        -> OCR parser

    otherwise
        -> Docling layout parser
    """

    def __init__(
        self,
        *,
        use_cache: bool | None = None,
    ):

        if use_cache is None:
            use_cache = (
                settings
                .document_cache_enabled
            )

        self.use_cache = (
            use_cache
        )

        self.cache = (
            DocumentCache()
        )

        self.inspector = (
            DocumentInspector()
        )

        self.fast_parser = (
            PyMuPDFParser()
        )

        self.layout_parser = (
            DoclingParser()
        )

        self.ocr_parser = (
            OCRParser()
        )

    # =====================================================
    # Parser selection
    # =====================================================

    def _select_parser(
        self,
        inspection: DocumentInspection,
    ):

        if inspection.fast_path_suitable:
            return self.fast_parser

        if inspection.likely_scanned:
            return self.ocr_parser

        return self.layout_parser

    # =====================================================
    # Public API
    # =====================================================

    def parse(
        self,
        path: str | Path,
    ) -> ParsedDocument:

        path = Path(
            path
        )

        if not path.exists():
            raise FileNotFoundError(
                f"Document not found: {path}"
            )

        if not path.is_file():
            raise ValueError(
                f"Document path is not a file: "
                f"{path}"
            )

        # -------------------------------------------------
        # Hash
        # -------------------------------------------------

        file_hash = (
            self.cache
            .calculate_file_hash(
                path
            )
        )

        # -------------------------------------------------
        # Cache
        # -------------------------------------------------

        if self.use_cache:

            cached = (
                self.cache.get(
                    file_hash
                )
            )

            if cached is not None:

                cached.metadata[
                    "cache_hit"
                ] = True

                return cached

        # -------------------------------------------------
        # Inspect
        # -------------------------------------------------

        inspection = (
            self.inspector.inspect(
                path
            )
        )

        # -------------------------------------------------
        # Parser routing
        # -------------------------------------------------

        parser = (
            self._select_parser(
                inspection
            )
        )

        document = (
            parser.parse(
                path,
                file_hash=file_hash,
            )
        )

        # -------------------------------------------------
        # Common metadata
        # -------------------------------------------------

        document.file_hash = (
            file_hash
        )

        if not document.page_count:
            document.page_count = (
                inspection.page_count
            )

        document.metadata[
            "cache_hit"
        ] = False

        document.metadata[
            "inspection"
        ] = (
            inspection.model_dump()
        )

        document.metadata[
            "selected_parser"
        ] = (
            parser.parser_name
        )

        # -------------------------------------------------
        # Cache
        # -------------------------------------------------

        if self.use_cache:

            self.cache.put(
                document
            )

        return document