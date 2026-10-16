# app/documents/chunking/structural.py

from uuid import uuid4

from app.core.config import settings

from app.documents.models import (
    ChunkBlockSpan,
    DocumentBlock,
    DocumentChunk,
    ParsedDocument,
)


BLOCK_SEPARATOR = "\n\n"


class StructuralChunker:
    """
    Structure-first chunker.

    Principles:

    1. Preserve complete blocks whenever possible.
    2. Preserve table blocks.
    3. Group nearby blocks before applying size limits.
    4. Split oversized individual blocks only when
       absolutely necessary.
    5. Preserve page and block provenance.
    """

    def __init__(
        self,
        *,
        max_chars: int | None = None,
        overlap_chars: int | None = None,
    ):

        self.max_chars = (
            max_chars
            if max_chars is not None
            else settings
            .document_chunk_max_chars
        )

        self.overlap_chars = (
            overlap_chars
            if overlap_chars is not None
            else settings
            .document_chunk_overlap_chars
        )

        if self.max_chars <= 0:
            raise ValueError(
                "max_chars must be > 0"
            )

        if self.overlap_chars < 0:
            raise ValueError(
                "overlap_chars must be >= 0"
            )

        if (
            self.overlap_chars
            >= self.max_chars
        ):
            raise ValueError(
                "overlap_chars must be "
                "smaller than max_chars"
            )

    # =====================================================
    # Oversized single block
    # =====================================================

    def _split_large_block(
        self,
        document: ParsedDocument,
        block: DocumentBlock,
    ) -> list[DocumentChunk]:

        text = (
            block.text.strip()
        )

        chunks: list[
            DocumentChunk
        ] = []

        start = 0
        part = 1

        while start < len(text):

            end = min(
                start
                + self.max_chars,
                len(text),
            )

            # Try not to cut through a line/sentence if
            # a reasonable boundary exists.
            if end < len(text):

                search_start = max(
                    start,
                    end - 500,
                )

                candidates = [
                    text.rfind(
                        "\n",
                        search_start,
                        end,
                    ),
                    text.rfind(
                        ". ",
                        search_start,
                        end,
                    ),
                ]

                boundary = max(
                    candidates
                )

                if boundary > start:
                    end = (
                        boundary + 1
                    )

            piece = (
                text[start:end]
                .strip()
            )

            if piece:

                chunks.append(
                    DocumentChunk(
                        id=str(
                            uuid4()
                        ),
                        document_id=(
                            document.id
                        ),
                        text=piece,
                        pages=[
                            block.page
                        ],
                        block_ids=[
                            block.id
                        ],
                        block_spans=[
                            ChunkBlockSpan(
                                block_id=block.id,
                                page=block.page,
                                start=0,
                                end=len(piece),
                            )
                        ],
                        section=(
                            block.section
                        ),
                        metadata={
                            "chunker": (
                                "structural"
                            ),
                            "split_block": (
                                True
                            ),
                            "part": part,
                        },
                    )
                )

                part += 1

            if end >= len(text):
                break

            start = max(
                end
                - self.overlap_chars,
                start + 1,
            )

        return chunks

    # =====================================================
    # Flush buffered blocks
    # =====================================================

    def _make_chunk(
        self,
        document: ParsedDocument,
        blocks: list[DocumentBlock],
    ) -> DocumentChunk:

        # Build the chunk text and record where each
        # block lands so quotes can be traced back to an
        # exact page/block later.
        parts: list[str] = []
        spans: list[ChunkBlockSpan] = []
        offset = 0

        for block in blocks:

            block_text = (
                block.text.strip()
            )

            if not block_text:
                continue

            if parts:
                offset += len(
                    BLOCK_SEPARATOR
                )

            spans.append(
                ChunkBlockSpan(
                    block_id=block.id,
                    page=block.page,
                    start=offset,
                    end=(
                        offset
                        + len(block_text)
                    ),
                )
            )

            parts.append(
                block_text
            )

            offset += len(
                block_text
            )

        text = BLOCK_SEPARATOR.join(
            parts
        )

        pages = sorted(
            {
                block.page
                for block in blocks
            }
        )

        block_ids = [
            block.id
            for block in blocks
        ]

        sections = [
            block.section
            for block in blocks
            if block.section
        ]

        section = (
            sections[0]
            if (
                sections
                and all(
                    value == sections[0]
                    for value in sections
                )
            )
            else None
        )

        return DocumentChunk(
            id=str(
                uuid4()
            ),
            document_id=(
                document.id
            ),
            text=text,
            pages=pages,
            block_ids=block_ids,
            block_spans=spans,
            section=section,
            metadata={
                "chunker": (
                    "structural"
                ),
                "split_block": (
                    False
                ),
            },
        )

    # =====================================================
    # Public API
    # =====================================================

    def chunk(
        self,
        document: ParsedDocument,
    ) -> list[DocumentChunk]:

        if not document.blocks:
            return []

        chunks: list[
            DocumentChunk
        ] = []

        buffer: list[
            DocumentBlock
        ] = []

        buffer_size = 0

        for block in document.blocks:

            text = (
                block.text.strip()
            )

            if not text:
                continue

            # ---------------------------------------------
            # Block is itself too large
            # ---------------------------------------------

            if len(text) > self.max_chars:

                if buffer:

                    chunks.append(
                        self._make_chunk(
                            document,
                            buffer,
                        )
                    )

                    buffer = []
                    buffer_size = 0

                chunks.extend(
                    self._split_large_block(
                        document,
                        block,
                    )
                )

                continue

            # ---------------------------------------------
            # Estimate separator cost
            # ---------------------------------------------

            separator_size = (
                2
                if buffer
                else 0
            )

            proposed_size = (
                buffer_size
                + separator_size
                + len(text)
            )

            # ---------------------------------------------
            # New structural boundary
            # ---------------------------------------------

            section_changed = (
                bool(buffer)
                and block.section
                and buffer[-1].section
                and block.section
                != buffer[-1].section
            )

            heading_boundary = (
                bool(buffer)
                and block.block_type
                == "heading"
            )

            size_boundary = (
                proposed_size
                > self.max_chars
            )

            if (
                section_changed
                or heading_boundary
                or size_boundary
            ):

                chunks.append(
                    self._make_chunk(
                        document,
                        buffer,
                    )
                )

                buffer = []
                buffer_size = 0

            buffer.append(
                block
            )

            buffer_size = sum(
                len(item.text.strip())
                for item in buffer
            ) + (
                max(
                    len(buffer) - 1,
                    0,
                )
                * 2
            )

        if buffer:

            chunks.append(
                self._make_chunk(
                    document,
                    buffer,
                )
            )

        return chunks