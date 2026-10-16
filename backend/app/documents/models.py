# app/documents/models.py

from typing import Any, Literal

from pydantic import BaseModel, Field


BlockType = Literal[
    "heading",
    "paragraph",
    "table",
    "list",
    "code",
    "image",
    "other",
]


class BoundingBox(BaseModel):
    x0: float
    y0: float
    x1: float
    y1: float


class DocumentBlock(BaseModel):
    """
    Smallest structured unit produced by the parser.
    """

    id: str

    page: int

    block_type: BlockType = "paragraph"

    text: str

    section: str | None = None

    bbox: BoundingBox | None = None

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )


class ParsedDocument(BaseModel):
    """
    Parser-independent representation of a document.

    Product code should consume this model and should
    never care whether parsing was performed by PyMuPDF,
    Docling, OCR, or another parser.
    """

    id: str

    filename: str

    file_hash: str | None = None

    page_count: int = 0

    blocks: list[DocumentBlock] = Field(
        default_factory=list
    )

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    @property
    def text(self) -> str:
        """
        Backward-friendly plain text view.

        The canonical representation is blocks.
        """

        return "\n\n".join(
            block.text
            for block in self.blocks
            if block.text.strip()
        )


class ChunkBlockSpan(BaseModel):
    """
    Location of one source block inside DocumentChunk.text.

    start/end are character offsets into the chunk text
    (end exclusive). They let downstream code resolve an
    exact quote back to the page and block it came from,
    instead of attributing it to the whole chunk.
    """

    block_id: str

    page: int

    start: int

    end: int


class DocumentChunk(BaseModel):
    """
    Structured unit passed to product extraction logic.
    """

    id: str

    document_id: str

    text: str

    pages: list[int] = Field(
        default_factory=list
    )

    block_ids: list[str] = Field(
        default_factory=list
    )

    # Optional, but populated by StructuralChunker.
    # Empty for chunkers without block provenance.
    block_spans: list[ChunkBlockSpan] = Field(
        default_factory=list
    )

    section: str | None = None

    metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    @property
    def page(self) -> int | None:
        """
        Temporary compatibility with your older extraction
        code which expects chunk.page.
        """

        if not self.pages:
            return None

        return self.pages[0]