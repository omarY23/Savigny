# app/product/extraction/__init__.py

# Lazy package exports (PEP 562). Importing app.product.extraction no longer
# eagerly loads every extractor (RequirementExtractor pulls app.documents,
# which pulls docling/pymupdf). Extractors load only when accessed, so the
# RequirementDecomposer and other lightweight modules can be imported and
# unit-tested without the document parsing stack installed.

__all__ = [
    "RequirementExtractor",
    "DeadlineExtractor",
    "ArtifactExtractor",
    "DocumentClassifier",
    "RequirementDecomposer",
]


def __getattr__(name):
    if name == "RequirementExtractor":
        from app.product.extraction.requirements import RequirementExtractor

        return RequirementExtractor

    if name == "DeadlineExtractor":
        from app.product.extraction.deadlines import DeadlineExtractor

        return DeadlineExtractor

    if name == "ArtifactExtractor":
        from app.product.extraction.artifacts import ArtifactExtractor

        return ArtifactExtractor

    if name == "DocumentClassifier":
        from app.product.extraction.classifier import DocumentClassifier

        return DocumentClassifier

    if name == "RequirementDecomposer":
        from app.product.extraction.decomposition import RequirementDecomposer

        return RequirementDecomposer

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
