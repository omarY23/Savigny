# app/api/routes/dependencies.py

from functools import lru_cache

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMPolicy,
    LLMRouter,
)

from app.product import (
    TenderAnalyzer,
)


# =========================================================
# Security policy
# =========================================================


@lru_cache
def get_llm_policy() -> LLMPolicy:
    """
    Default security policy.

    External inference is allowed only for public
    documents.

    Internal, confidential and restricted information
    remains local/private.
    """

    return LLMPolicy(
        allow_external_public=True,
        allow_external_internal=False,
        allow_external_confidential=False,
        allow_external_restricted=False,
    )


# =========================================================
# LLM router
# =========================================================


@lru_cache
def get_llm_router() -> LLMRouter:

    return LLMRouter(
        policy=get_llm_policy()
    )


# =========================================================
# Document parser
# =========================================================


@lru_cache
def get_document_parser() -> DocumentParser:
    """
    Shared local document parser.

    Parsing and OCR remain local.
    """

    return DocumentParser(
        use_cache=True
    )


# =========================================================
# Structural chunker
# =========================================================


@lru_cache
def get_structural_chunker() -> StructuralChunker:

    return StructuralChunker()


# =========================================================
# Tender analyzer
# =========================================================


@lru_cache
def get_tender_analyzer() -> TenderAnalyzer:
    """
    Default analyzer for confidential procurement
    documents.

    This deliberately defaults to CONFIDENTIAL.

    Therefore future external providers cannot be used
    unless the routing policy explicitly permits them.
    """

    return TenderAnalyzer(
        llm_router=(
            get_llm_router()
        ),
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        ),
        chunker=(
            get_structural_chunker()
        ),
    )