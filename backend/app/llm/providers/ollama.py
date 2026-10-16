# app/llm/providers/ollama.py

import logging
from typing import Type, TypeVar

from ollama import Client

from pydantic import (
    BaseModel,
    ValidationError,
)

from app.core.config import settings
from app.llm.base import LLMProvider


logger = logging.getLogger(
    __name__
)


T = TypeVar(
    "T",
    bound=BaseModel,
)


class OllamaProvider(
    LLMProvider,
):

    def __init__(
        self,
        *,
        model: str,
        base_url: str | None = None,
    ):

        self._model = model

        self._base_url = (
            base_url
            or settings.ollama_base_url
        )

        self.client = Client(
            host=self._base_url
        )

    # =====================================================
    # Provider metadata
    # =====================================================

    @property
    def provider_name(
        self,
    ) -> str:
        return "ollama"

    @property
    def model_name(
        self,
    ) -> str:
        return self._model

    @property
    def is_external(
        self,
    ) -> bool:
        return False

    # =====================================================
    # Structured generation
    # =====================================================

    def structured(
        self,
        *,
        system: str,
        prompt: str,
        schema: Type[T],
        strict_schema: bool = False,
        max_retries: int | None = None,
    ) -> T:

        if max_retries is None:
            max_retries = (
                settings.llm_max_retries
            )

        total_attempts = (
            max_retries + 1
        )

        response_format = (
            schema.model_json_schema()
            if strict_schema
            else "json"
        )

        last_error: Exception | None = None

        for attempt in range(
            total_attempts
        ):

            content = ""

            try:

                response = (
                    self.client.chat(
                        model=self._model,
                        messages=[
                            {
                                "role": "system",
                                "content": system,
                            },
                            {
                                "role": "user",
                                "content": prompt,
                            },
                        ],
                        format=response_format,
                        options={
                            "temperature": (
                                settings
                                .llm_temperature
                            ),
                            "num_ctx": (
                                settings
                                .llm_context_size
                            ),
                            "num_predict": (
                                settings
                                .llm_max_output_tokens
                            ),
                        },
                    )
                )

                content = (
                    response[
                        "message"
                    ][
                        "content"
                    ]
                )

                return (
                    schema
                    .model_validate_json(
                        content
                    )
                )

            except (
                ValidationError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:

                last_error = exc

                # Validation messages quote input values,
                # so only the type is logged by default.
                logger.warning(
                    "Local LLM output rejected: "
                    "model=%s attempt=%d/%d error=%s",
                    self._model,
                    attempt + 1,
                    total_attempts,
                    type(exc).__name__,
                )

                if settings.llm_log_content:

                    logger.debug(
                        "Error detail: %s",
                        exc,
                    )

                    if content:
                        logger.debug(
                            "Model output preview: %s",
                            content[:1500],
                        )

        raise RuntimeError(
            "LLM failed to produce valid "
            "structured JSON after "
            f"{total_attempts} attempt(s) "
            f"({type(last_error).__name__})."
        ) from last_error