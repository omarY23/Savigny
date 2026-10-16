from pydantic import BaseModel

from app.core.config import settings

from app.llm.providers.api import (
    APIProvider,
)

# Live LLM script: run with
#     python -m tests.llm.test_api_provider
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


    class TestOutput(BaseModel):
        message: str


    assert settings.groq_api_key

    provider = APIProvider(
        model=settings.groq_fast_model,
        provider_name="groq",
        api_key=settings.groq_api_key,
        base_url=settings.groq_base_url,
    )


    result = provider.structured(
        system=(
            "Return structured output."
        ),
        prompt=(
            'Return message="hello".'
        ),
        schema=TestOutput,
        strict_schema=True,
    )


    print(
        "\nProvider:",
        provider.provider_name,
    )

    print(
        "Model:",
        provider.model_name,
    )

    print(
        "External:",
        provider.is_external,
    )

    print(
        "Result:",
        result,
    )


    assert (
        result.message.lower()
        == "hello"
    )

    print(
        "\nAPI PROVIDER OK"
    )


if __name__ == "__main__":
    main()
