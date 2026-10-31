# app/api/routes/dependencies.py

from functools import lru_cache
from app.documents.chunking.pages import PageContextChunker

from app.core.config import settings

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMPolicy,
    LLMRouter,
)

from app.product.compliance.assessor import (
    BidAssessor,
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

    By default external inference is allowed only for
    public data. LLM_EXTERNAL_MAX_SENSITIVITY raises the
    ceiling explicitly (see core/config.py).
    """

    levels = ["public", "internal", "confidential", "restricted"]
    ceiling = settings.llm_external_max_sensitivity.lower()
    allowed = levels[: levels.index(ceiling) + 1] if ceiling in levels else ["public"]

    return LLMPolicy(
        allow_external_public="public" in allowed,
        allow_external_internal="internal" in allowed,
        allow_external_confidential="confidential" in allowed,
        allow_external_restricted="restricted" in allowed,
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

    Requirement decomposition produces compliance
    sub-checks; it belongs to the compliance stage and is
    skipped for tender-side extraction.
    """

    return TenderAnalyzer(
        llm_router=(
            get_llm_router()
        ),
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        ),
        allow_external=settings.llm_allow_external,
        chunker=(
            PageContextChunker()
        ),
        decompose=False,
    )

# =========================================================
# Bid compliance
# =========================================================


@lru_cache
def get_bid_assessor() -> BidAssessor:
    """
    Bid documents are confidential bidder data: local
    unless external processing is explicitly enabled.
    """

    return BidAssessor(
        llm=get_llm_router().fast(
            sensitivity=DataSensitivity.CONFIDENTIAL,
            allow_external=settings.llm_allow_external,
        )
    )
