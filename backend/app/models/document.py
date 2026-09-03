from pydantic import BaseModel, Field

from app.core.enums import DocumentType


class DocumentChunk(BaseModel):
    id: str

    document_id: str
    filename: str

    page: int | None = None
    section: str | None = None
    heading: str | None = None

    text: str


class ParsedDocument(BaseModel):
    id: str
    filename: str

    document_type: DocumentType = DocumentType.UNKNOWN

    text: str

    chunks: list[DocumentChunk] = Field(
        default_factory=list
    )