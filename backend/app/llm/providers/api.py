# app/llm/providers/api.py

import logging
import json
import re
import time
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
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
from app.llm.progress import emit
from app.llm.usage import reserve


class ProviderRateLimitError(RuntimeError):
    """Quota exhaustion must not restart the structured-output retry loop."""


class StructuredOutputError(RuntimeError):
    """Only invalid model output is eligible for smaller-batch recovery."""


class RequestTooLargeError(RuntimeError):
    """An unchanged HTTP 413 request must never be retried."""


class ProviderConnectionError(RuntimeError):
    """Transport failure, separate from model output and schema repair."""


@dataclass
class _RateLimitBudget:
    waited: float = 0.0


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
        fallback_model: str | None = None,
    ):

        if not api_key:
            raise ValueError(
                "API key is required."
            )

        self._model = model
        self._fallback_model = fallback_model if fallback_model != model else None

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
    def _error_metadata(response: httpx.Response) -> dict:
        try:
            body = response.json()
            error = body.get("error", {}) if isinstance(body, dict) else {}
            return error if isinstance(error, dict) else {}
        except ValueError:
            return {}

    @staticmethod
    def _safe_error_code(value) -> str:
        # Error messages and failed generations can echo document content.
        # Log protocol identifiers only, never arbitrary provider text.
        return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", value) else "unknown"

    @staticmethod
    def _defaults_only(original, validated) -> bool:
        if isinstance(original, dict) and isinstance(validated, dict):
            return all(key in validated and APIProvider._defaults_only(value, validated[key])
                       for key, value in original.items())
        if isinstance(original, list) and isinstance(validated, list):
            return len(original) == len(validated) and all(
                APIProvider._defaults_only(a, b) for a, b in zip(original, validated))
        return type(original) is type(validated) and original == validated

    @staticmethod
    def _recover_declared_defaults(response: httpx.Response, schema: Type[T]) -> T | None:
        error = APIProvider._error_metadata(response)
        if response.status_code != 400 or error.get("code") != "json_validate_failed":
            return None
        generation = error.get("failed_generation")
        if not isinstance(generation, str) or not generation.strip():
            return None
        try:
            candidate = json.loads(generation)
            validated = schema.model_validate_json(generation, strict=True)
        except (ValueError, TypeError):
            return None
        # Recover omitted schema defaults only. Never remap invalid enums,
        # coerce values, or discard unknown fields to force a successful parse.
        if APIProvider._defaults_only(candidate, validated.model_dump(mode="json")):
            return validated
        return None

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
            error = APIProvider._error_metadata(response)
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
        budget: _RateLimitBudget | None = None,
    ) -> httpx.Response:
        """
        POST, waiting out HTTP 429 responses. Rate limiting is
        not an output failure, so it does not use up retries.
        """

        budget = budget if budget is not None else _RateLimitBudget()

        connection_failures = 0
        while True:
            reserve(payload, self.provider_name)
            emit({"phase": "requesting", "provider": self.provider_name})
            try:
                response = httpx.post(
                    url, headers=headers, json=payload, timeout=self._timeout,
                )
                connection_failures = 0
            except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
                connection_failures += 1
                chain, cause = [], exc
                while cause is not None and len(chain) < 8:
                    chain.append(type(cause).__name__)
                    cause = cause.__cause__
                logger.warning("External connection failure: provider=%s model=%s attempt=%d/%d causes=%s",
                               self.provider_name, self.model_name, connection_failures,
                               settings.external_connect_retries + 1, chain)
                if connection_failures > settings.external_connect_retries:
                    emit({})
                    raise ProviderConnectionError(
                        f"Cannot connect to {self.provider_name} after {connection_failures} attempts "
                        f"(error={type(exc).__name__}). No HTTP response was received. "
                        "Check internet, DNS, proxy/VPN and TLS certificates. "
                        "This is a connection failure, not a structured-output or token-limit error."
                    ) from exc
                delay = min(60.0, settings.external_connect_retry_delay_seconds * 2 ** (connection_failures - 1))
                emit({"phase": "connection_retry", "provider": self.provider_name,
                      "retry_at": (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()})
                time.sleep(delay)
                continue

            if response.status_code != 429:
                emit({})
                return response

            try:
                delay = float(
                    response.headers.get("retry-after", "")
                )
            except ValueError:
                try:
                    delay = (parsedate_to_datetime(response.headers.get("retry-after", ""))
                             - datetime.now(timezone.utc)).total_seconds()
                except (ValueError, TypeError, OverflowError):
                    delay = 10.0
            delay = max(delay, 1.0) if math.isfinite(delay) else 10.0

            if budget.waited + delay > settings.external_rate_limit_wait_seconds:
                emit({})
                raise ProviderRateLimitError(
                    f"{self.provider_name} rate limit reached (HTTP 429, model={self.model_name}). "
                    f"Retry after {math.ceil(delay)} seconds. Automatic rate-limit wait budget exhausted; "
                    "try analysing again later. Successful responses are cached when caching is enabled."
                )

            logger.warning(
                "Rate limited by %s; waiting %.0fs",
                self.provider_name,
                delay,
            )

            emit({"phase": "rate_limited", "provider": self.provider_name,
                  "retry_at": (datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat()})
            budget.waited += delay
            time.sleep(delay)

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
        _rate_limit_budget: _RateLimitBudget | None = None,
    ) -> T:

        rate_limit_budget = _rate_limit_budget if _rate_limit_budget is not None else _RateLimitBudget()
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
        last_status = None
        last_code = "unknown"
        output_failure = False

        # =================================================
        # Execute
        # =================================================

        for attempt in range(
            total_attempts
        ):

            content = ""
            output_failure = False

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
                    rate_limit_budget,
                )
                last_status = response.status_code
                metadata = self._error_metadata(response)
                last_code = self._safe_error_code(metadata.get("code"))
                if response.status_code == 413:
                    raise RequestTooLargeError(
                        f"External request too large (provider={self.provider_name}, "
                        f"model={self.model_name}, schema={schema.__name__}, status=413, code={last_code}). "
                        "Reduce source context or output size; the unchanged request was not retried."
                    )
                recovered = self._recover_declared_defaults(response, schema)
                if recovered is not None:
                    logger.info("External LLM response accepted using declared defaults: provider=%s model=%s schema=%s",
                                self.provider_name, self.model_name, schema.__name__)
                    if settings.llm_cache_enabled:
                        self.cache.put(key=cache_key, value=recovered)
                    return recovered

                feedback = self._schema_feedback(
                    response
                )

                if feedback is not None:
                    output_failure = True
                    # Let the model correct its own invalid output
                    # instead of repeating it at temperature 0.
                    payload["messages"] = payload["messages"][:2] + feedback
                    # Provider schema enforcement can reject otherwise repairable
                    # generations. Retry in JSON mode, retaining the complete
                    # schema in the instruction and validating locally below.
                    payload["response_format"] = {"type": "json_object"}
                    payload["messages"][0] = {"role": "system", "content": (
                        system + "\nReturn a JSON object matching this JSON schema exactly:\n"
                        + json.dumps(raw_schema, ensure_ascii=False))}

                if (
                    response.status_code
                    >= 400
                ):

                    logger.warning(
                        "External LLM HTTP error: "
                        "provider=%s model=%s schema=%s status=%d code=%s",
                        self.provider_name,
                        self.model_name,
                        schema.__name__,
                        response.status_code,
                        last_code,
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
                output_failure = output_failure or isinstance(exc, ValidationError)
                if isinstance(exc, ValidationError):
                    # Local validation failures need actionable feedback too.
                    # Send field paths/error types, without echoing input values.
                    errors = [{"loc": list(e["loc"]), "type": e["type"]}
                              for e in exc.errors(include_input=False, include_context=False)]
                    payload["messages"] = payload["messages"][:2] + [
                        {"role": "assistant", "content": content},
                        {"role": "user", "content": "Return the complete corrected JSON. Validation errors: "
                         + json.dumps(errors)},
                    ]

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

        if output_failure and self._fallback_model:
            logger.warning("Structured-output repair exhausted; switching model: provider=%s from_model=%s to_model=%s schema=%s",
                           self.provider_name, self.model_name, self._fallback_model, schema.__name__)
            fallback = APIProvider(model=self._fallback_model, provider_name=self.provider_name,
                                   api_key=self._api_key, base_url=self._base_url, timeout=self._timeout)
            return fallback.structured(system=system, prompt=prompt, schema=schema,
                                       strict_schema=strict_schema, max_retries=max_retries,
                                       _rate_limit_budget=rate_limit_budget)

        error_type = StructuredOutputError if output_failure else RuntimeError
        raise error_type(
            "External LLM failed to "
            "produce valid structured "
            f"output after {total_attempts} "
            f"attempt(s) "
            f"(provider={self.provider_name}, model={self.model_name}, "
            f"schema={schema.__name__}, status={last_status}, code={last_code}, "
            f"error={type(last_error).__name__})."
        ) from last_error
