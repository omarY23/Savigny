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

# Words shorter than this are mostly function words in any
# language; they do not make a passage relevant on their own.
MIN_CONTENT_TOKEN = 4
MIN_SHARED_TERMS = 2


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

        self.vocabularies = [
            set(tokens)
            for tokens in self.tokenized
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

        # Candidates must share content words with the query. BM25 only
        # ranks them: its IDF is degenerate for tiny corpora (a one-page
        # bid document), where even a perfect match can score <= 0.
        query_terms = {
            token
            for token in self._tokenize(query)
            if len(token) >= MIN_CONTENT_TOKEN
        }
        # Short queries: one shared content word; sentences: two.
        needed = (
            min(1, len(query_terms))
            if len(query_terms) <= 3
            else MIN_SHARED_TERMS
        )

        relevant = [
            (index, score)
            for index, score in ranked
            if needed
            and len(query_terms & self.vocabularies[index]) >= needed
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