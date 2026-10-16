# tests/fakes.py

"""
Offline test doubles.

FakeLLM returns canned structured responses so extraction
logic (grounding, normalization, deduplication) can be
tested deterministically without Ollama or an API.
"""

from app.documents.chunking.structural import (
    StructuralChunker,
)
from app.documents.models import (
    DocumentBlock,
    DocumentChunk,
    ParsedDocument,
)
from app.llm.base import LLMProvider


class FakeLLM(LLMProvider):
    """
    responses:
        Either a single response returned for every call,
        a dict mapping schema class -> response, or a list
        of responses returned in call order.
    """

    def __init__(
        self,
        responses,
    ):
        self._responses = responses
        self.calls: list[dict] = []

    def structured(
        self,
        *,
        system,
        prompt,
        schema,
        strict_schema=False,
        max_retries=None,
    ):

        self.calls.append(
            {
                "system": system,
                "prompt": prompt,
                "schema": schema,
            }
        )

        responses = self._responses

        if isinstance(responses, dict):
            return responses[schema]

        if isinstance(responses, list):
            return responses[
                len(self.calls) - 1
            ]

        return responses

    @property
    def provider_name(self):
        return "fake"

    @property
    def model_name(self):
        return "fake"

    @property
    def is_external(self):
        return False


def make_chunk(
    blocks: list[tuple[int, str]],
    *,
    document_id: str = "doc-1",
) -> DocumentChunk:
    """
    Build one structural chunk from (page, text) blocks,
    exactly as the production chunker would.
    """

    document = ParsedDocument(
        id=document_id,
        filename="test.pdf",
        page_count=max(
            page
            for page, _ in blocks
        ),
        blocks=[
            DocumentBlock(
                id=f"p{page}-b{index}",
                page=page,
                text=text,
            )
            for index, (page, text) in enumerate(
                blocks,
                start=1,
            )
        ],
    )

    chunks = StructuralChunker(
        max_chars=100_000,
        overlap_chars=0,
    ).chunk(document)

    assert len(chunks) == 1

    return chunks[0]
