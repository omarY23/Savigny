# app/documents/parsers/pymupdf_parser.py

from pathlib import Path
from uuid import uuid4

import pymupdf

from app.documents.models import (
    BoundingBox,
    DocumentBlock,
    ParsedDocument,
)


class PyMuPDFParser:
    """
    Fast parser for PDFs containing usable native text.

    No OCR.
    No network.
    """

    parser_name = "pymupdf"

    def parse(
        self,
        path: str | Path,
        *,
        file_hash: str | None = None,
    ) -> ParsedDocument:

        path = Path(path)

        pdf = pymupdf.open(
            str(path)
        )

        document_id = str(
            uuid4()
        )

        blocks: list[
            DocumentBlock
        ] = []

        page_count = len(
            pdf
        )

        try:

            for page_number, page in enumerate(
                pdf,
                start=1,
            ):

                raw_blocks = (
                    page.get_text(
                        "blocks",
                        sort=True,
                    )
                )

                # Preserve detected table rows and columns as a single source
                # unit instead of treating each column as unrelated paragraphs.
                tables = list(page.find_tables().tables)
                entries = []
                for table in tables:
                    rows = table.extract()
                    text = "\n".join(" | ".join((cell or "").strip() for cell in row) for row in rows)
                    if text.strip():
                        entries.append((*table.bbox, text, "table", {"rows": rows}))
                for raw in raw_blocks:
                    if len(raw) < 5 or not str(raw[4]).strip():
                        continue
                    rect = pymupdf.Rect(raw[:4])
                    # Remove only fully enclosed text blocks. Mixed blocks are
                    # retained, so detecting a table cannot lose nearby prose.
                    if any(pymupdf.Rect(table.bbox).contains(rect) for table in tables):
                        continue
                    entries.append((*raw[:4], raw[4], "paragraph", {}))
                raw_blocks = sorted(entries, key=lambda entry: (entry[1], entry[0]))

                for block_index, raw in enumerate(
                    raw_blocks,
                    start=1,
                ):

                    # PyMuPDF text block:
                    #
                    # x0, y0, x1, y1,
                    # text,
                    # block_no,
                    # block_type

                    if len(raw) < 5:
                        continue

                    text = str(
                        raw[4]
                    ).strip()

                    if not text:
                        continue

                    bbox = BoundingBox(
                        x0=float(raw[0]),
                        y0=float(raw[1]),
                        x1=float(raw[2]),
                        y1=float(raw[3]),
                    )

                    block_id = (
                        f"p{page_number}"
                        f"-b{block_index}"
                    )

                    blocks.append(
                        DocumentBlock(
                            id=block_id,
                            page=page_number,
                            block_type=raw[5],
                            text=text,
                            bbox=bbox,
                            metadata={
                                **raw[6],
                                "parser": (
                                    self.parser_name
                                ),
                                "source_block": (
                                    block_index
                                ),
                            },
                        )
                    )

        finally:
            pdf.close()

        return ParsedDocument(
            id=document_id,
            filename=path.name,
            file_hash=file_hash,
            page_count=page_count,
            blocks=blocks,
            metadata={
                "parser": (
                    self.parser_name
                ),
            },
        )
