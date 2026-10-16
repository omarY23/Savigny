# app/documents/parsers/docling_parser.py

from pathlib import Path
from uuid import uuid4

from app.documents.models import (
    BoundingBox,
    DocumentBlock,
    ParsedDocument,
)


# Repeated page furniture; carries no tender content and
# would otherwise be duplicated on every page.
_SKIPPED_LABELS = frozenset(
    {
        "page_header",
        "page_footer",
    }
)

_BLOCK_TYPES = {
    "title": "heading",
    "section_header": "heading",
    "table": "table",
    "list_item": "list",
    "code": "code",
    "picture": "image",
}


class DoclingParser:
    """
    Layout-aware fallback parser.

    Used when fast native PDF extraction does not appear
    sufficiently reliable.

    Docling items are mapped to DocumentBlock one by one so
    each block keeps its real page number. If the installed
    docling-core version does not expose items as expected,
    the parser falls back to splitting exported markdown,
    which has no page provenance (flagged in metadata).
    """

    parser_name = "docling"

    def __init__(
        self,
    ):

        # Created on first use. Building a Docling
        # converter loads layout models, which is slow and
        # unnecessary for documents that take the fast
        # PyMuPDF path.
        self._converter = None

    @property
    def converter(
        self,
    ):

        if self._converter is None:

            from docling.document_converter import (
                DocumentConverter,
            )

            self._converter = (
                DocumentConverter()
            )

        return self._converter

    # =====================================================
    # Item mapping (preferred: keeps page provenance)
    # =====================================================

    @staticmethod
    def _item_label(
        item,
    ) -> str:

        label = getattr(
            item,
            "label",
            "",
        )

        return str(
            getattr(
                label,
                "value",
                label,
            )
        ).casefold()

    @staticmethod
    def _item_text(
        item,
        document,
        label: str,
    ) -> str:

        if (
            label == "table"
            and hasattr(
                item,
                "export_to_markdown",
            )
        ):

            # Newer docling-core versions expect the
            # owning document; older ones take no args.
            try:
                return item.export_to_markdown(
                    doc=document
                )

            except TypeError:
                return item.export_to_markdown()

        return (
            getattr(
                item,
                "text",
                "",
            )
            or ""
        )

    @staticmethod
    def _bbox(
        provenance,
    ) -> BoundingBox | None:

        raw_box = getattr(
            provenance,
            "bbox",
            None,
        )

        if raw_box is None:
            return None

        try:
            return BoundingBox(
                x0=float(raw_box.l),
                y0=float(raw_box.t),
                x1=float(raw_box.r),
                y1=float(raw_box.b),
            )

        except (
            AttributeError,
            TypeError,
            ValueError,
        ):
            return None

    def _blocks_from_items(
        self,
        document,
    ) -> list[DocumentBlock]:

        blocks: list[
            DocumentBlock
        ] = []

        current_section: str | None = None
        last_page = 1

        for item, _level in (
            document.iterate_items()
        ):

            label = self._item_label(
                item
            )

            if label in _SKIPPED_LABELS:
                continue

            text = self._item_text(
                item,
                document,
                label,
            ).strip()

            if not text:
                continue

            provenance = (
                getattr(
                    item,
                    "prov",
                    None,
                )
                or []
            )

            page = last_page
            bbox = None

            if provenance:

                page = int(
                    getattr(
                        provenance[0],
                        "page_no",
                        last_page,
                    )
                )

                bbox = self._bbox(
                    provenance[0]
                )

            last_page = page

            block_type = _BLOCK_TYPES.get(
                label,
                "paragraph",
            )

            if block_type == "heading":
                current_section = text

            blocks.append(
                DocumentBlock(
                    id=(
                        f"p{page}"
                        f"-d{len(blocks) + 1}"
                    ),
                    page=page,
                    block_type=block_type,
                    text=text,
                    section=current_section,
                    bbox=bbox,
                    metadata={
                        "parser": (
                            self.parser_name
                        ),
                        "docling_label": label,
                        "page_provenance": bool(
                            provenance
                        ),
                    },
                )
            )

        return blocks

    # =====================================================
    # Markdown fallback (no page provenance)
    # =====================================================

    def _blocks_from_markdown(
        self,
        document,
    ) -> list[DocumentBlock]:

        markdown = (
            document
            .export_to_markdown()
        )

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

            if section.startswith(
                "#"
            ):
                block_type = "heading"

            elif (
                "|" in section
                and "\n" in section
            ):
                block_type = "table"

            elif section.startswith(
                (
                    "- ",
                    "* ",
                )
            ):
                block_type = "list"

            else:
                block_type = "paragraph"

            blocks.append(
                DocumentBlock(
                    id=(
                        f"d-b{index}"
                    ),
                    page=1,
                    block_type=block_type,
                    text=section,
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

        return blocks

    # =====================================================
    # Public API
    # =====================================================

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

        blocks: list[
            DocumentBlock
        ] = []

        if hasattr(
            document,
            "iterate_items",
        ):

            try:
                blocks = (
                    self._blocks_from_items(
                        document
                    )
                )

            except (
                AttributeError,
                TypeError,
                ValueError,
            ):
                # Unexpected docling-core shape: fall back
                # to markdown rather than failing the parse.
                blocks = []

        page_provenance = bool(
            blocks
        )

        if not blocks:

            blocks = (
                self._blocks_from_markdown(
                    document
                )
            )

        pages = getattr(
            document,
            "pages",
            None,
        )

        page_count = (
            len(pages)
            if pages
            else 0
        )

        return ParsedDocument(
            id=str(
                uuid4()
            ),
            filename=path.name,
            file_hash=file_hash,
            page_count=page_count,
            blocks=blocks,
            metadata={
                "parser": (
                    self.parser_name
                ),
                "page_provenance": (
                    page_provenance
                ),
            },
        )
