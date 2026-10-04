# app/llm/models.py

from enum import Enum

from pydantic import BaseModel


class ModelStrength(
    str,
    Enum,
):
    FAST = "fast"
    STRONG = "strong"


class ProviderType(
    str,
    Enum,
):
    LOCAL = "local"
    EXTERNAL = "external"


class LLMRequestContext(BaseModel):
    """
    Metadata used by the router.

    No document content is stored here.
    """

    task: str | None = None

    strength: ModelStrength = (
        ModelStrength.FAST
    )

    sensitivity: str = "confidential"

    allow_external: bool = False