# from uuid import uuid4

# from app.models.document import (
#     DocumentChunk,
#     ParsedDocument,
# )


# class SimpleChunker:

#     def __init__(
#         self,
#         max_chars: int = 2500,
#     ):
#         self.max_chars = max_chars

#     def chunk(
#         self,
#         document: ParsedDocument,
#     ) -> list[DocumentChunk]:

#         paragraphs = (
#             document.text.split("\n\n")
#         )

#         chunks = []

#         buffer = ""

#         for paragraph in paragraphs:

#             if (
#                 len(buffer)
#                 + len(paragraph)
#                 > self.max_chars
#             ):

#                 if buffer.strip():
#                     chunks.append(
#                         DocumentChunk(
#                             id=str(uuid4()),
#                             document_id=document.id,
#                             filename=document.filename,
#                             text=buffer.strip(),
#                         )
#                     )

#                 buffer = ""

#             buffer += paragraph + "\n\n"

#         if buffer.strip():

#             chunks.append(
#                 DocumentChunk(
#                     id=str(uuid4()),
#                     document_id=document.id,
#                     filename=document.filename,
#                     text=buffer.strip(),
#                 )
#             )

#         document.chunks = chunks

#         return chunks

# app/parsing/chunker.py
from uuid import uuid4

from app.models.document import (
    DocumentChunk,
    ParsedDocument,
)


class SimpleChunker:
    """Paragraph-based chunking with paragraph-level overlap.

    Overlap is carried forward as whole paragraphs, not a raw character
    slice — this avoids cutting a word in half at the boundary (which
    corrupts whatever gets extracted from that fragment), while still
    ensuring content near a boundary appears fully in at least one chunk.
    """

    def __init__(
        self,
        max_chars: int = 2500,
        overlap_chars: int = 300,
    ):
        if overlap_chars >= max_chars:
            raise ValueError(
                "overlap_chars must be smaller than max_chars"
            )
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars

    def chunk(self, document: ParsedDocument) -> list[DocumentChunk]:

        all_paragraphs = document.text.split("\n\n")

        chunks: list[DocumentChunk] = []
        current: list[str] = []
        current_len = 0

        def emit():
            nonlocal current, current_len
            text = "\n\n".join(current).strip()
            if text:
                chunks.append(
                    DocumentChunk(
                        id=str(uuid4()),
                        document_id=document.id,
                        filename=document.filename,
                        text=text,
                    )
                )

            # Carry forward trailing whole paragraphs as overlap context.
            overlap: list[str] = []
            length = 0
            for p in reversed(current):
                length += len(p) + 2
                if length > self.overlap_chars:
                    break
                overlap.insert(0, p)

            current = overlap
            current_len = sum(len(p) + 2 for p in overlap)

        for paragraph in all_paragraphs:
            if current and current_len + len(paragraph) > self.max_chars:
                emit()

            current.append(paragraph)
            current_len += len(paragraph) + 2

        if current:
            emit()

        document.chunks = chunks
        return chunks