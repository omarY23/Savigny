# app/product/retrieval/bm25.py

import re
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.documents.models import (
    DocumentChunk,
)


_TOKEN = re.compile(
    r"\w+"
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

        # Unicode word tokens: punctuation is not glued to
        # words ("vorlegen." == "vorlegen"); works for any
        # script with word characters.
        return _TOKEN.findall(
            text.casefold()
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

        # A chunk sharing no informative term with the
        # query scores <= 0; it is not potential evidence.
        relevant = [
            (index, score)
            for index, score in ranked
            if score > 0
        ]

        for index, score in (
            relevant[:top_k]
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