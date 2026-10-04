# app/llm/base.py

from abc import ABC, abstractmethod
from typing import Type, TypeVar

from pydantic import BaseModel


T = TypeVar(
    "T",
    bound=BaseModel,
)


class LLMProvider(ABC):
    """
    Provider-independent LLM interface.

    Implementations may use:
    - Ollama
    - an external API
    - a private cloud endpoint
    - an on-prem inference server

    Product code should never depend on those
    implementations directly.
    """

    @abstractmethod
    def structured(
        self,
        *,
        system: str,
        prompt: str,
        schema: Type[T],
        strict_schema: bool = False,
        max_retries: int | None = None,
    ) -> T:
        """
        Generate structured output validated against
        a Pydantic schema.
        """

        raise NotImplementedError

    @property
    @abstractmethod
    def provider_name(
        self,
    ) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def model_name(
        self,
    ) -> str:
        raise NotImplementedError

    @property
    @abstractmethod
    def is_external(
        self,
    ) -> bool:
        raise NotImplementedError