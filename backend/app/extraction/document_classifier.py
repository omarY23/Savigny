from pydantic import BaseModel

from app.core.enums import DocumentType
from app.llm.ollama_client import LocalLLM
from app.models.document import ParsedDocument


class ClassificationResult(BaseModel):
    document_type: DocumentType

    confidence: float

    explanation: str


class DocumentClassifier:

    def __init__(self):

        self.llm = LocalLLM()

    def classify(
        self,
        document: ParsedDocument,
    ) -> ClassificationResult:

        text = document.text[:8000]

        prompt = f"""
Classify this procurement document.

Possible types:

- tender
- certificate
- financial_statement
- reference
- declaration
- pricing
- company_information
- form
- technical_proposal
- contract
- unknown

Document:

{text}
"""

        result = self.llm.structured(
            system=(
                "You classify procurement and "
                "tender-related documents."
            ),
            prompt=prompt,
            schema=ClassificationResult,
        )

        document.document_type = (
            result.document_type
        )

        return result