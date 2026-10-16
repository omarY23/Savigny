# tests/llm/test_router.py

from app.core.config import settings

from app.llm.policy import (
    DataSensitivity,
)

from app.llm.router import (
    LLMRouter,
)

# Live LLM script: run with
#     python -m tests.llm.test_router
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


    router = LLMRouter()


    fast = router.fast(
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        )
    )

    strong = router.strong(
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        )
    )


    print(
        "\nFAST PROVIDER:",
        fast.provider_name,
    )

    print(
        "FAST MODEL:",
        fast.model_name,
    )

    print(
        "FAST EXTERNAL:",
        fast.is_external,
    )


    print(
        "\nSTRONG PROVIDER:",
        strong.provider_name,
    )

    print(
        "STRONG MODEL:",
        strong.model_name,
    )

    print(
        "STRONG EXTERNAL:",
        strong.is_external,
    )


    assert (
        fast.model_name
        == settings.ollama_fast_model
    )

    assert (
        strong.model_name
        == settings.ollama_strong_model
    )

    assert fast.is_external is False

    assert strong.is_external is False


    print(
        "\nLLM ROUTER OK"
    )


if __name__ == "__main__":
    main()
