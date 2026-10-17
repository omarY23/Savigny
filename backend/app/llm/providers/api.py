# app/llm/providers/api.py

import logging
import time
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


logger = logging.getLogger(
    __name__
)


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
    # Schema repair
    # =====================================================

    @staticmethod
    def _schema_feedback(
        response: httpx.Response,
    ) -> list[dict] | None:
        """
        For a provider-side schema rejection, the follow-up
        messages that show the model its invalid output and
        the validation error.
        """

        if response.status_code != 400:
            return None

        try:
            error = response.json().get("error", {})
        except ValueError:
            return None

        if error.get("code") != "json_validate_failed":
            return None

        return [
            {
                "role": "assistant",
                "content": error.get("failed_generation", ""),
            },
            {
                "role": "user",
                "content": (
                    "That output does not match the schema: "
                    f"{error.get('message', '')} "
                    "Return the complete corrected JSON, using "
                    "only allowed values."
                ),
            },
        ]

    # =====================================================
    # Rate limits
    # =====================================================

    def _post_with_rate_limit(
        self,
        url: str,
        headers: dict,
        payload: dict,
    ) -> httpx.Response:
        """
        POST, waiting out HTTP 429 responses. Rate limiting is
        not an output failure, so it does not use up retries.
        """

        waited = 0.0

        while True:

            response = httpx.post(
                url,
                headers=headers,
                json=payload,
                timeout=self._timeout,
            )

            if response.status_code != 429:
                return response

            try:
                delay = float(
                    response.headers.get("retry-after", "")
                )
            except ValueError:
                delay = 10.0

            delay = min(max(delay, 1.0), 60.0)

            if waited + delay > settings.external_rate_limit_wait_seconds:
                return response

            logger.info(
                "Rate limited by %s; waiting %.0fs",
                self.provider_name,
                delay,
            )

            time.sleep(delay)
            waited += delay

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
                schema=schema,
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

                logger.debug(
                    "LLM cache hit: %s %s %s",
                    self.provider_name,
                    self.model_name,
                    schema.__name__,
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

        else:

            # Still use structured output, but allow the
            # provider's best-effort schema mode.
            api_schema = raw_schema

        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": (
                    schema
                    .__name__
                    .lower()
                ),
                "strict": strict_schema,
                "schema": (
                    api_schema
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
                .external_max_output_tokens
            ),
            "response_format": (
                response_format
            ),
        }

        if "gpt-oss" in self._model and settings.external_reasoning_effort:
            payload["reasoning_effort"] = (
                settings.external_reasoning_effort
            )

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

            # Metadata only: no prompt or output content.
            logger.info(
                "External LLM request: provider=%s "
                "model=%s schema=%s strict=%s "
                "prompt_chars=%d attempt=%d/%d",
                self.provider_name,
                self.model_name,
                schema.__name__,
                strict_schema,
                len(prompt),
                attempt + 1,
                total_attempts,
            )

            try:

                response = self._post_with_rate_limit(
                    url,
                    headers,
                    payload,
                )

                feedback = self._schema_feedback(
                    response
                )

                if feedback is not None:
                    # Let the model correct its own invalid output
                    # instead of repeating it at temperature 0.
                    payload["messages"] = payload["messages"][:2] + feedback

                if (
                    response.status_code
                    >= 400
                ):

                    logger.warning(
                        "External LLM HTTP error: "
                        "provider=%s model=%s status=%d",
                        self.provider_name,
                        self.model_name,
                        response.status_code,
                    )

                    # Provider error bodies can echo the
                    # generated (confidential) content.
                    if settings.llm_log_content:
                        logger.debug(
                            "Provider error body: %s",
                            response.text[:4000],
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

                # Exception messages (notably pydantic
                # validation errors) quote input values,
                # so only the type is logged by default.
                logger.warning(
                    "External LLM output rejected: "
                    "provider=%s model=%s attempt=%d/%d "
                    "error=%s",
                    self.provider_name,
                    self.model_name,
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
            "External LLM failed to "
            "produce valid structured "
            f"output after {total_attempts} "
            f"attempt(s) "
            f"({type(last_error).__name__})."
        ) from last_error
