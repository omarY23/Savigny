# app/product/compliance/matcher.py

from app.product.models.compliance import (
    EvidenceMatch,
)

from app.product.models.requirements import (
    Requirement,
)

from app.product.retrieval.bm25 import (
    BM25Retriever,
)


class EvidenceMatcher:

    def __init__(
        self,
        retriever: BM25Retriever,
    ):

        self.retriever = retriever

    def match(
        self,
        requirement: Requirement,
        *,
        top_k: int = 5,
    ) -> list[
        EvidenceMatch
    ]:

        query = (
            requirement.title
            + " "
            + requirement.description
        )

        results = (
            self.retriever.search(
                query,
                top_k=top_k,
            )
        )

        matches = []

        for result in results:

            matches.append(
                EvidenceMatch(
                    document_id=(
                        result
                        .chunk
                        .document_id
                    ),
                    chunk_id=(
                        result
                        .chunk
                        .id
                    ),
                    quote=(
                        result
                        .chunk
                        .text
                    ),
                    score=(
                        result.score
                    ),
                )
            )

        return matches