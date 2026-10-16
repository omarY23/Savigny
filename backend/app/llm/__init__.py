# app/llm/__init__.py

# Lazy package exports (PEP 562). Importing app.llm no longer eagerly loads the
# LLM router and its provider backends (ollama / external API / pydantic-settings
# config). Those load only when LLMRouter is actually accessed, so lightweight
# modules such as app.llm.base can be imported and unit-tested without the
# heavy LLM/document stack installed.

__all__ = [
    "LLMProvider",
    "LLMRouter",
    "LLMPolicy",
    "DataSensitivity",
    "ModelStrength",
    "ProviderType",
    "LLMRequestContext",
]


def __getattr__(name):
    if name == "LLMProvider":
        from app.llm.base import LLMProvider

        return LLMProvider

    if name == "LLMRequestContext":
        from app.llm.models import LLMRequestContext

        return LLMRequestContext

    if name == "ModelStrength":
        from app.llm.models import ModelStrength

        return ModelStrength

    if name == "ProviderType":
        from app.llm.models import ProviderType

        return ProviderType

    if name == "DataSensitivity":
        from app.llm.policy import DataSensitivity

        return DataSensitivity

    if name == "LLMPolicy":
        from app.llm.policy import LLMPolicy

        return LLMPolicy

    if name == "LLMRouter":
        from app.llm.router import LLMRouter

        return LLMRouter

    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}"
    )
