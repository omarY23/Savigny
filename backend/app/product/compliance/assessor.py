# app/product/compliance/assessor.py

"""
Bid-side compliance assessment.

For every tender requirement:

1. BM25 retrieves candidate passages from the bid documents.
   No candidate at all -> MISSING (no LLM call).
2. The LLM judges, in batches, whether the candidates state that the
   requirement is satisfied, contradicted, or neither, and must quote the
   decisive sentence verbatim.
3. The quote is grounded in the retrieved bid text. Only a grounded
   "satisfied" becomes PASS and only a grounded "contradicted" becomes FAIL;
   everything else is REVIEW. The LLM can never produce PASS without
   verbatim evidence from the bid.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from app.documents.models import DocumentChunk
from app.llm.base import LLMProvider
from app.product.grounding import ground
from app.product.retrieval.bm25 import BM25Retriever

Verdict = Literal["satisfied", "contradicted", "insufficient"]

TOP_K = 3
SNIPPET_CHARS = 700
BATCH_SIZE = 6


@dataclass(frozen=True)
class TenderRequirement:
    external_id: str
    text: str


class Assessment(BaseModel):
    index: int
    verdict: Verdict
    quote: str = ""
    reason: str = ""


class AssessmentBatch(BaseModel):
    items: list[Assessment] = Field(default_factory=list)


SYSTEM_PROMPT = """
You check whether a bid answers procurement requirements.

Judge only from the supplied bid excerpts. Never assume facts that are
not written there. Copy quotes character for character.

Return output exactly matching the supplied schema.
"""

PROMPT_TEMPLATE = """
For each requirement decide, using ONLY its bid excerpts:

satisfied     the excerpts explicitly state that the bidder meets it
contradicted  the excerpts explicitly state something that violates it
insufficient  the excerpts do not clearly settle it

quote: the decisive sentence copied exactly from the excerpts
       (empty when insufficient).
reason: one short sentence in the language of the requirement.

Return one item per index.

REQUIREMENTS WITH BID EXCERPTS:

{items}
"""


class BidAssessor:

    def __init__(self, llm: LLMProvider):
        self.llm = llm

    def assess(
        self,
        requirements: list[TenderRequirement],
        chunks: list[DocumentChunk],
        documents: dict[str, str],
        on_progress: Callable[[int, int], None] | None = None,
    ) -> list[dict]:
        """
        Return Person 2 ComplianceResultIn-shaped results.

        documents maps document_id -> filename for evidence references.
        """

        retriever = BM25Retriever(chunks)
        results: dict[str, dict] = {}
        pending: list[tuple[TenderRequirement, list[DocumentChunk]]] = []

        for requirement in requirements:
            hits = [hit.chunk for hit in retriever.search(requirement.text, top_k=TOP_K)]
            if hits:
                pending.append((requirement, hits))
            else:
                results[requirement.external_id] = _result(
                    requirement, "MISSING", "No matching passage was found in the bid documents."
                )

        batches = [pending[i:i + BATCH_SIZE] for i in range(0, len(pending), BATCH_SIZE)]

        for number, batch in enumerate(batches):
            if on_progress is not None:
                on_progress(number, len(batches))
            for requirement, hits, assessment in self._assess_batch(batch):
                results[requirement.external_id] = _decide(requirement, hits, assessment, documents)

        if on_progress is not None:
            on_progress(len(batches), len(batches))

        return [results[requirement.external_id] for requirement in requirements]

    def _assess_batch(self, batch):
        items = [
            {
                "index": index,
                "requirement": requirement.text,
                "bid_excerpts": [chunk.text[:SNIPPET_CHARS] for chunk in hits],
            }
            for index, (requirement, hits) in enumerate(batch)
        ]

        response = self.llm.structured(
            system=SYSTEM_PROMPT,
            prompt=PROMPT_TEMPLATE.format(items=json.dumps(items, ensure_ascii=False, indent=1)),
            schema=AssessmentBatch,
            strict_schema=True,
        )

        by_index = {item.index: item for item in response.items}

        for index, (requirement, hits) in enumerate(batch):
            yield requirement, hits, by_index.get(index)


def _decide(
    requirement: TenderRequirement,
    hits: list[DocumentChunk],
    assessment: Assessment | None,
    documents: dict[str, str],
) -> dict:

    if assessment is None or assessment.verdict == "insufficient":
        reason = (assessment.reason if assessment else "") or "Potential evidence found; needs manual review."
        best = hits[0]
        return _result(requirement, "REVIEW", reason, _evidence(best, best.text[:300], best.page, documents))

    # The decisive quote must exist verbatim in a retrieved bid excerpt.
    for chunk in hits:
        grounded = ground(assessment.quote, chunk)
        if grounded is not None:
            status = "PASS" if assessment.verdict == "satisfied" else "FAIL"
            evidence = _evidence(chunk, grounded.text, grounded.source.page, documents)
            return _result(requirement, status, assessment.reason or grounded.text, evidence)

    best = hits[0]
    return _result(
        requirement,
        "REVIEW",
        "The decisive statement could not be verified in the bid text.",
        _evidence(best, best.text[:300], best.page, documents),
    )


def _evidence(chunk: DocumentChunk, quote: str, page: int | None, documents: dict[str, str]) -> dict:
    return {
        "document_name": documents.get(chunk.document_id, ""),
        "quote": quote,
        "page": page,
        "score": None,
    }


def _result(requirement: TenderRequirement, status: str, reason: str, evidence: dict | None = None) -> dict:
    return {
        "requirement_external_id": requirement.external_id,
        "status": status,
        "reason": reason,
        "evidence_document": evidence["document_name"] if evidence else "",
        "evidence_page": evidence["page"] if evidence else None,
        "checks": [
            {
                "check_type": "evidence",
                "label": "Bid evidence",
                "status": status,
                "reason": reason,
                "expected_value": "",
                "actual_value": "",
                "evidence": [evidence] if evidence else [],
            }
        ],
    }
