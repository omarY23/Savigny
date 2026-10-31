"""Page context keeps table headers, rows and nearby instructions together."""

from itertools import groupby

from app.documents.chunking.structural import StructuralChunker
from app.documents.models import ParsedDocument


class PageContextChunker(StructuralChunker):
    def chunk(self, document: ParsedDocument):
        chunks = []
        for _, blocks in groupby(document.blocks, key=lambda block: block.page):
            blocks = list(blocks)
            chunks.append(self._make_chunk(document, blocks))
        return chunks
