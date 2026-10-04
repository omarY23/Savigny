# app/llm/providers/api.py

from copy import deepcopy
from typing import Type, TypeVar

import httpx

from pydantic import (
    BaseModel,
    ValidationError,
)

from app.core.config import settings
from app.llm.base import LLMProvider
from app.llm.cache import LLMCache


T = TypeVar(
    "T",
    bound=BaseModel,
)


def _prepare_strict_schema(
    schema: dict,
) -> dict:

    schema = deepcopy(
        schema
    )

    def process(
        node,
    ):
        if isinstance(
            node,
            dict,
        ):

            # Remove defaults that are unnecessary
            # for constrained structured output.
            node.pop(
                "default",
                None,
            )

            # -----------------------------------------
            # Object
            # -----------------------------------------

            if (
                node.get("type")
                == "object"
                or "properties" in node
            ):

                properties = (
                    node.get(
                        "properties",
                        {},
                    )
                )

                node[
                    "additionalProperties"
                ] = False

                node[
                    "required"
                ] = list(
                    properties.keys()
                )

                for value in (
                    properties.values()
                ):
                    process(
                        value
                    )

            # -----------------------------------------
            # Array
            # -----------------------------------------

            if "items" in node:

                process(
                    node["items"]
                )

            # -----------------------------------------
            # Composition / union
            # -----------------------------------------

            for keyword in (
                "anyOf",
                "oneOf",
                "allOf",
            ):

                if keyword in node:

                    for value in (
                        node[keyword]
                    ):
                        process(
                            value
                        )

            # -----------------------------------------
            # Definitions
            # -----------------------------------------

            if "$defs" in node:

                for value in (
                    node[
                        "$defs"
                    ].values()
                ):
                    process(
                        value
                    )

        elif isinstance(
            node,
            list,
        ):

            for value in node:

                process(
                    value
                )

    process(
        schema
    )

    return schema
class APIProvider(
    LLMProvider,
):

    def __init__(
        self,
        *,
        model: str,
        provider_name: str,
        api_key: str,
        base_url: str,
        timeout: float = 120.0,
    ):

        if not api_key:
            raise ValueError(
                "API key is required."
            )

        self._model = model

        self._provider_name = (
            provider_name
        )

        self._api_key = (
            api_key
        )

        self._base_url = (
            base_url.rstrip("/")
        )

        self._timeout = (
            timeout
        )

        self.cache = (
            LLMCache()
        )

    # =====================================================
    # Metadata
    # =====================================================

    @property
    def provider_name(
        self,
    ) -> str:
        return (
            self._provider_name
        )

    @property
    def model_name(
        self,
    ) -> str:
        return (
            self._model
        )

    @property
    def is_external(
        self,
    ) -> bool:
        return True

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
                settings
                .llm_max_retries
            )

        total_attempts = (
            max_retries + 1
        )

        # =================================================
        # Cache
        # =================================================

        cache_key = (
            self.cache.make_key(
                provider_name=(
                    self.provider_name
                ),
                model_name=(
                    self.model_name
                ),
                system=system,
                prompt=prompt,
                schema_name=(
                    schema.__name__
                ),
                strict_schema=(
                    strict_schema
                ),
            )
        )

        if (
            settings
            .llm_cache_enabled
        ):

            cached = (
                self.cache.get(
                    key=cache_key,
                    schema=schema,
                )
            )

            if cached is not None:

                print(
                    "[LLM CACHE HIT] "
                    f"{self.provider_name} "
                    f"{self.model_name}"
                )

                return cached

        # =================================================
        # Schema
        # =================================================

        raw_schema = (
            schema
            .model_json_schema()
        )

        if strict_schema:

            api_schema = (
                _prepare_strict_schema(
                    raw_schema
                )
            )

            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": (
                        schema
                        .__name__
                        .lower()
                    ),
                    "strict": True,
                    "schema": (
                        api_schema
                    ),
                },
            }

        else:

            # Still use structured output, but allow the
            # provider's best-effort schema mode.
            response_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": (
                        schema
                        .__name__
                        .lower()
                    ),
                    "strict": False,
                    "schema": (
                        raw_schema
                    ),
                },
            }

        # =================================================
        # Request
        # =================================================

        payload = {
            "model": (
                self._model
            ),
            "messages": [
                {
                    "role": "system",
                    "content": (
                        system
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        prompt
                    ),
                },
            ],
            "temperature": (
                settings
                .llm_temperature
            ),
            "max_completion_tokens": (
                settings
                .llm_max_output_tokens
            ),
            "response_format": (
                response_format
            ),
        }

        headers = {
            "Authorization": (
                f"Bearer "
                f"{self._api_key}"
            ),
            "Content-Type": (
                "application/json"
            ),
        }

        url = (
            f"{self._base_url}"
            f"/chat/completions"
        )

        last_error: (
            Exception | None
        ) = None

        # =================================================
        # Execute
        # =================================================

        for attempt in range(
            total_attempts
        ):

            content = ""

            try:
                print(
                    "\n[API REQUEST]"
                )

                print(
                    "Model:",
                    self._model,
                )

                print(
                    "Strict:",
                    strict_schema,
                )

                print(
                    "Max completion tokens:",
                    settings.llm_max_output_tokens,
                )

                print(
                    "Schema:",
                    schema.__name__,
                )

                print(
                    "Prompt chars:",
                    len(prompt),
                )
                
                response = (
                    httpx.post(
                        url,
                        headers=headers,
                        json=payload,
                        timeout=(
                            self._timeout
                        ),
                    )
                )

                # -----------------------------------------
                # Better API error reporting
                # -----------------------------------------

                if (
                    response.status_code
                    >= 400
                ):

                    print(
                        "\n"
                        "[APIProvider] "
                        "HTTP error"
                    )

                    print(
                        "Status:",
                        response.status_code,
                    )

                    print(
                        "Provider:",
                        self.provider_name,
                    )

                    print(
                        "Model:",
                        self.model_name,
                    )

                    print(
                        "\nResponse body:"
                    )

                    print(
                        response.text[:4000]
                    )

                    response.raise_for_status()

                data = (
                    response.json()
                )

                content = (
                    data[
                        "choices"
                    ][0][
                        "message"
                    ][
                        "content"
                    ]
                )

                validated = (
                    schema
                    .model_validate_json(
                        content
                    )
                )

                # -----------------------------------------
                # Cache successful validated result
                # -----------------------------------------

                if (
                    settings
                    .llm_cache_enabled
                ):

                    self.cache.put(
                        key=cache_key,
                        value=validated,
                    )

                return validated

            except (
                httpx.HTTPError,
                ValidationError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:

                last_error = exc

                print(
                    "\n"
                    "[APIProvider] "
                    "Request/output error "
                    f"on attempt "
                    f"{attempt + 1}/"
                    f"{total_attempts}"
                )

                print(
                    "Provider:",
                    self.provider_name,
                )

                print(
                    "Model:",
                    self.model_name,
                )

                print(
                    "Error:",
                    exc,
                )

                if content:

                    print(
                        "\n"
                        "Model output preview:"
                    )

                    print(
                        content[:1500]
                    )

                    print(
                        "\n"
                        "--- END PREVIEW ---"
                    )

        raise RuntimeError(
            "External LLM failed to "
            "produce valid structured "
            "output."
        ) from last_error