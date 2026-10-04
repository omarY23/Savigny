# tests/llm/test_provider.py

from pydantic import BaseModel

from app.core.config import settings

from app.llm.providers.ollama import (
    OllamaProvider,
)


class TestOutput(BaseModel):
    message: str


provider = OllamaProvider(
    model=settings.ollama_fast_model
)

result = provider.structured(
    system=(
        "Return only structured output."
    ),
    prompt=(
        'Return the message "hello".'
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

assert (
    provider.is_external
    is False
)

print(
    "\nOLLAMA PROVIDER OK"
)