# app/product/retrieval/bm25.py

from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.documents.models import (
    DocumentChunk,
)


@dataclass
class RetrievalResult:
    chunk: DocumentChunk

    score: float


class BM25Retriever:

    def __init__(
        self,
        chunks: list[
            DocumentChunk
        ],
    ):

        self.chunks = chunks

        self.tokenized = [
            self._tokenize(
                chunk.text
            )
            for chunk in chunks
        ]

        self.index = (
            BM25Okapi(
                self.tokenized
            )
            if self.tokenized
            else None
        )

    @staticmethod
    def _tokenize(
        text: str,
    ) -> list[str]:

        return (
            text.casefold()
            .split()
        )

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
    ) -> list[
        RetrievalResult
    ]:

        if self.index is None:
            return []

        scores = (
            self.index.get_scores(
                self._tokenize(
                    query
                )
            )
        )

        ranked = sorted(
            enumerate(scores),
            key=lambda item: item[1],
            reverse=True,
        )

        results = []

        for index, score in (
            ranked[:top_k]
        ):

            results.append(
                RetrievalResult(
                    chunk=(
                        self.chunks[
                            index
                        ]
                    ),
                    score=float(
                        score
                    ),
                )
            )

        return results