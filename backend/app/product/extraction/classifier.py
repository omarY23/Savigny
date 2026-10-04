# app/product/extraction/classifier.py

from typing import Literal

from pydantic import BaseModel

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider


DocumentRole = Literal[
    "tender",
    "bid",
    "contract",
    "attachment",
    "evidence",
    "unknown",
]


class ClassificationResult(
    BaseModel
):
    role: DocumentRole

    confidence: float

    reason: str


class DocumentClassifier:

    def __init__(
        self,
        llm: LLMProvider,
    ):
        self.llm = llm

    def classify(
        self,
        chunk: DocumentChunk,
    ) -> ClassificationResult:

        return self.llm.structured(
            system="""
Classify the supplied procurement-related text.

Use only the supplied content.

Return output matching the schema.
""",
            prompt=f"""
Classify this text into one of:

tender
bid
contract
attachment
evidence
unknown

TEXT:

{chunk.text}
""",
            schema=(
                ClassificationResult
            ),
            strict_schema=True,
        )