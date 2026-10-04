# app/documents/parsers/docling_parser.py

from pathlib import Path
from uuid import uuid4

from docling.document_converter import (
    DocumentConverter,
)

from app.documents.models import (
    DocumentBlock,
    ParsedDocument,
)


class DoclingParser:
    """
    Layout-aware fallback parser.

    Used when fast native PDF extraction does not appear
    sufficiently reliable.
    """

    parser_name = "docling"

    def __init__(
        self,
    ):

        self.converter = (
            DocumentConverter()
        )

    def parse(
        self,
        path: str | Path,
        *,
        file_hash: str | None = None,
    ) -> ParsedDocument:

        path = Path(path)

        result = (
            self.converter.convert(
                str(path)
            )
        )

        document = (
            result.document
        )

        markdown = (
            document
            .export_to_markdown()
        )

        document_id = str(
            uuid4()
        )

        # Initial generic Docling integration.
        #
        # We deliberately keep its structured output
        # isolated behind this parser interface.
        #
        # We can later map individual Docling items,
        # tables and page provenance into DocumentBlock
        # without changing product code.

        blocks: list[
            DocumentBlock
        ] = []

        sections = [
            section.strip()
            for section in markdown.split(
                "\n\n"
            )
            if section.strip()
        ]

        for index, section in enumerate(
            sections,
            start=1,
        ):

            stripped = (
                section.strip()
            )

            if stripped.startswith(
                "#"
            ):
                block_type = (
                    "heading"
                )

            elif (
                "|" in stripped
                and "\n" in stripped
            ):
                block_type = (
                    "table"
                )

            elif stripped.startswith(
                (
                    "- ",
                    "* ",
                )
            ):
                block_type = (
                    "list"
                )

            else:
                block_type = (
                    "paragraph"
                )

            blocks.append(
                DocumentBlock(
                    id=(
                        f"d-b{index}"
                    ),
                    page=1,
                    block_type=(
                        block_type
                    ),
                    text=stripped,
                    metadata={
                        "parser": (
                            self.parser_name
                        ),
                        "page_provenance": (
                            False
                        ),
                    },
                )
            )

        return ParsedDocument(
            id=document_id,
            filename=path.name,
            file_hash=file_hash,
            page_count=0,
            blocks=blocks,
            metadata={
                "parser": (
                    self.parser_name
                ),
                "page_provenance": False,
            },
        )