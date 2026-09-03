from pydantic import BaseModel, Field

from app.llm.ollama_client import LocalLLM
from app.models.document import DocumentChunk


class RequiredForm(BaseModel):
    name: str

    required: bool

    signature_required: bool | None = None

    description: str | None = None

    source_quote: str


class FormExtraction(BaseModel):
    forms: list[RequiredForm] = Field(
        default_factory=list
    )


class FormDetector:

    def __init__(self):

        self.llm = LocalLLM()

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[RequiredForm]:

        prompt = f"""
Identify forms, attachments, certificates or
documents that the bidder is instructed to
submit or complete.

Examples:

Formblatt 124
Preisblatt
Eigenerklärung
Handelsregisterauszug
Versicherungsnachweis
Referenzliste

TEXT:

{chunk.text}
"""

        result = self.llm.structured(
            system=(
                "Extract explicitly requested "
                "submission documents."
            ),
            prompt=prompt,
            schema=FormExtraction,
        )

        return result.forms