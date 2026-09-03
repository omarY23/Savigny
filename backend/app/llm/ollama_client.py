from typing import Type, TypeVar

from ollama import Client
from pydantic import BaseModel, ValidationError

from app.core.config import settings


T = TypeVar(
    "T",
    bound=BaseModel,
)


class LocalLLM:

    def __init__(
        self,
        model: str | None = None,
    ):
        self.client = Client(
            host=settings.ollama_host
        )

        self.model = (
            model
            or settings.ollama_fast_model
        )

    def structured(
        self,
        system: str,
        prompt: str,
        schema: Type[T],
        max_retries: int = 1,
        strict_schema: bool = False,
    ) -> T:

        last_error = None

        # Choose decoding strategy based on task.
        response_format = (
            schema.model_json_schema()
            if strict_schema
            else "json"
        )

        for attempt in range(
            max_retries + 1
        ):

            retry_instruction = ""

            if attempt > 0:
                retry_instruction = """

The previous response did not match the required
output structure.

Return the COMPLETE result again.

Do not omit required fields.
Do not add explanations.
"""

            response = self.client.chat(
                model=self.model,

                messages=[
                    {
                        "role": "system",
                        "content": (
                            system
                            + """

Return only valid JSON.
Do not use markdown.
Do not include text outside the JSON.
"""
                            + retry_instruction
                        ),
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],

                format=response_format,

                options={
                    "temperature": 0,
                    "num_ctx": 4096,
                    "num_predict": 4096,
                },
            )

            content = (
                response.message.content.strip()
            )

            try:
                return schema.model_validate_json(
                    content
                )

            except ValidationError as error:
                last_error = error

                print(
                    f"\n[LocalLLM] Invalid structured "
                    f"output on attempt "
                    f"{attempt + 1}/"
                    f"{max_retries + 1}"
                )

                print("Validation error:")
                print(error)

                print("\nModel output preview:")
                print(content[:1500])

                print(
                    "\n--- END PREVIEW ---\n"
                )

        raise RuntimeError(
            "LLM failed to produce valid "
            "structured JSON."
        ) from last_error