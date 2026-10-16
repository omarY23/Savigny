# app/product/compliance/__init__.py

# Lazy package exports (PEP 562). Importing app.product.compliance no longer
# eagerly loads the EvidenceMatcher (which pulls the BM25 retriever and
# rank-bm25). Heavy dependencies load only when EvidenceMatcher is accessed,
# so the deterministic checkers and check engine can be imported and
# unit-tested without the retrieval/document stack installed.

__all__ = [
    "EvidenceMatcher",
    "ComplianceEngine",
    "CheckEngine",
]


def __getattr__(name):
    if name == "EvidenceMatcher":
        from app.product.compliance.matcher import EvidenceMatcher

        return EvidenceMatcher

    if name == "ComplianceEngine":
        from app.product.compliance.engine import ComplianceEngine

        return ComplianceEngine

    if name == "CheckEngine":
        from app.product.compliance.check_engine import CheckEngine

        return CheckEngine

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
