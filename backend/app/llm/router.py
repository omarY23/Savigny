# app/llm/router.py

from app.core.config import settings

from app.llm.base import LLMProvider

from app.llm.models import (
    LLMRequestContext,
    ModelStrength,
)

from app.llm.policy import (
    DataSensitivity,
    LLMPolicy,
)

from app.llm.providers.ollama import (
    OllamaProvider,
)

from app.llm.providers.api import (
    APIProvider,
)


class LLMRouter:

    def __init__(
        self,
        policy: LLMPolicy | None = None,
    ):

        self.policy = (
            policy
            or LLMPolicy()
        )

        # =================================================
        # Local
        # =================================================

        self._fast_local = (
            OllamaProvider(
                model=(
                    settings
                    .ollama_fast_model
                )
            )
        )

        self._strong_local = (
            OllamaProvider(
                model=(
                    settings
                    .ollama_strong_model
                )
            )
        )

        # =================================================
        # External
        # =================================================

        self._fast_external = None
        self._strong_external = None

        if (
            settings.groq_enabled
            and settings.groq_api_key
        ):

            self._fast_external = (
                APIProvider(
                    model=(
                        settings
                        .groq_fast_model
                    ),
                    provider_name="groq",
                    fallback_model=settings.groq_strong_model,
                    api_key=(
                        settings.groq_api_key
                    ),
                    base_url=(
                        settings.groq_base_url
                    ),
                )
            )

            self._strong_external = (
                APIProvider(
                    model=(
                        settings
                        .groq_strong_model
                    ),
                    provider_name="groq",
                    api_key=(
                        settings.groq_api_key
                    ),
                    base_url=(
                        settings.groq_base_url
                    ),
                )
            )

    # =====================================================
    # Routing
    # =====================================================

    def provider_for(
        self,
        context: LLMRequestContext,
    ) -> LLMProvider:

        sensitivity = (
            DataSensitivity(
                context.sensitivity
            )
        )

        external_allowed = (
            context.allow_external
            and self.policy.external_allowed(
                sensitivity
            )
        )

        if external_allowed:

            if (
                context.strength
                == ModelStrength.STRONG
                and self._strong_external
            ):
                return (
                    self._strong_external
                )

            if self._fast_external:
                return (
                    self._fast_external
                )

        # Safe fallback: local

        if (
            context.strength
            == ModelStrength.STRONG
        ):
            return (
                self._strong_local
            )

        return self._fast_local

    # =====================================================
    # Convenience
    # =====================================================

    def fast(
        self,
        *,
        sensitivity: DataSensitivity = (
            DataSensitivity.CONFIDENTIAL
        ),
        allow_external: bool = False,
    ) -> LLMProvider:

        return self.provider_for(
            LLMRequestContext(
                strength=(
                    ModelStrength.FAST
                ),
                sensitivity=(
                    sensitivity.value
                ),
                allow_external=(
                    allow_external
                ),
            )
        )

    def strong(
        self,
        *,
        sensitivity: DataSensitivity = (
            DataSensitivity.CONFIDENTIAL
        ),
        allow_external: bool = False,
    ) -> LLMProvider:

        return self.provider_for(
            LLMRequestContext(
                strength=(
                    ModelStrength.STRONG
                ),
                sensitivity=(
                    sensitivity.value
                ),
                allow_external=(
                    allow_external
                ),
            )
        )
