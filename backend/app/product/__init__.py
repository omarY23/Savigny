# app/product/__init__.py

# Lazy package exports (PEP 562). Importing app.product no longer eagerly loads
# the TenderAnalyzer (which pulls the document parsing stack and LLM router).
# Heavy dependencies load only when TenderAnalyzer is actually accessed, so
# pure-logic modules (models, contract, decomposition) can be imported and
# unit-tested without docling/pymupdf/ollama/pydantic-settings installed.

__all__ = [
    "TenderAnalyzer",
    "TenderAnalysis",
    "build_requirements_contract",
    "condition_to_contract",
    "requirement_to_contract",
    "check_verdict_to_contract",
    "compliance_check_to_contract",
]


def __getattr__(name):
    if name == "TenderAnalyzer":
        from app.product.analyzer import TenderAnalyzer

        return TenderAnalyzer

    if name == "TenderAnalysis":
        from app.product.models.compliance import TenderAnalysis

        return TenderAnalysis

    if name == "build_requirements_contract":
        from app.product.contract import build_requirements_contract

        return build_requirements_contract

    if name == "condition_to_contract":
        from app.product.contract import condition_to_contract

        return condition_to_contract

    if name == "requirement_to_contract":
        from app.product.contract import requirement_to_contract

        return requirement_to_contract

    if name == "check_verdict_to_contract":
        from app.product.contract import check_verdict_to_contract

        return check_verdict_to_contract

    if name == "compliance_check_to_contract":
        from app.product.contract import compliance_check_to_contract

        return compliance_check_to_contract

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
