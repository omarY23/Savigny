# tests/product/test_bm25.py

from app.documents.models import DocumentChunk
from app.product.retrieval.bm25 import BM25Retriever


def _chunk(index: int, text: str) -> DocumentChunk:
    return DocumentChunk(
        id=f"c{index}",
        document_id="bid-1",
        text=text,
    )


CHUNKS = [
    _chunk(1, "Wir legen einen Projektplan vor."),
    _chunk(2, "Unsere Haftpflichtversicherung deckt 5 Mio. EUR."),
    _chunk(3, "ISO 27001 Zertifikat gueltig bis 2027."),
    _chunk(4, "Referenzen: Stadt Bonn, Stadt Koeln."),
]


def test_punctuation_does_not_block_matches() -> None:
    [best, *_] = BM25Retriever(CHUNKS).search("projektplan vorlegen vor")

    assert best.chunk.id == "c1"


def test_unrelated_chunks_are_not_returned() -> None:
    assert BM25Retriever(CHUNKS).search("Datenschutzfolgenabschaetzung") == []


def test_empty_index() -> None:
    assert BM25Retriever([]).search("anything") == []
