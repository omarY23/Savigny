# tests/llm/test_external_router.py

from app.llm import (
    DataSensitivity,
    LLMPolicy,
    LLMRouter,
)

# Live LLM script: run with
#     python -m tests.llm.test_external_router
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


    policy = LLMPolicy(
        allow_external_public=True,
        allow_external_internal=False,
        allow_external_confidential=False,
        allow_external_restricted=False,
    )

    router = LLMRouter(
        policy=policy
    )


    # =========================================================
    # Public synthetic data
    # =========================================================

    public_provider = router.fast(
        sensitivity=DataSensitivity.PUBLIC,
        allow_external=True,
    )


    print(
        "\nPUBLIC + EXTERNAL ALLOWED"
    )

    print(
        "Provider:",
        public_provider.provider_name,
    )

    print(
        "Model:",
        public_provider.model_name,
    )

    print(
        "External:",
        public_provider.is_external,
    )


    assert (
        public_provider.is_external
        is True
    )

    assert (
        public_provider.provider_name
        == "groq"
    )


    # =========================================================
    # Confidential data
    # =========================================================

    confidential_provider = router.fast(
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        ),
        allow_external=True,
    )


    print(
        "\nCONFIDENTIAL + EXTERNAL REQUESTED"
    )

    print(
        "Provider:",
        confidential_provider.provider_name,
    )

    print(
        "Model:",
        confidential_provider.model_name,
    )

    print(
        "External:",
        confidential_provider.is_external,
    )


    assert (
        confidential_provider.is_external
        is False
    )

    assert (
        confidential_provider.provider_name
        == "ollama"
    )


    print(
        "\nSECURITY ROUTING OK"
    )


if __name__ == "__main__":
    main()
