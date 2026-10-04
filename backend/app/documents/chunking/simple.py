# app/documents/chunking/simple.py

from uuid import uuid4

from app.documents.models import (
    DocumentChunk,
    ParsedDocument,
)


class SimpleChunker:
    """
    Compatibility/basic text chunker.

    StructuralChunker should become the production default.
    """

    def __init__(
        self,
        *,
        max_chars: int = 2500,
        overlap_chars: int = 200,
    ):

        if max_chars <= 0:
            raise ValueError(
                "max_chars must be > 0"
            )

        if overlap_chars < 0:
            raise ValueError(
                "overlap_chars must be >= 0"
            )

        if overlap_chars >= max_chars:
            raise ValueError(
                "overlap_chars must be "
                "smaller than max_chars"
            )

        self.max_chars = (
            max_chars
        )

        self.overlap_chars = (
            overlap_chars
        )

    def chunk(
        self,
        document: ParsedDocument,
    ) -> list[DocumentChunk]:

        text = (
            document.text.strip()
        )

        if not text:
            return []

        chunks: list[
            DocumentChunk
        ] = []

        start = 0

        while start < len(text):

            end = min(
                start + self.max_chars,
                len(text),
            )

            chunk_text = (
                text[start:end]
                .strip()
            )

            if chunk_text:

                chunks.append(
                    DocumentChunk(
                        id=str(
                            uuid4()
                        ),
                        document_id=(
                            document.id
                        ),
                        text=(
                            chunk_text
                        ),
                        metadata={
                            "chunker": (
                                "simple"
                            ),
                            "start_char": (
                                start
                            ),
                            "end_char": (
                                end
                            ),
                        },
                    )
                )

            if end >= len(text):
                break

            start = (
                end
                - self.overlap_chars
            )

        return chunks