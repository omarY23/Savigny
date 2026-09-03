from pydantic import BaseModel, Field

from app.llm.ollama_client import LocalLLM
from app.models.requirement import (
    Requirement,
    RequirementCondition,
)


class RawCondition(BaseModel):
    field: str

    operator: str | None = None

    value: str | float | int | None = None

    unit: str | None = None

    description: str


class DecompositionResult(BaseModel):
    conditions: list[RawCondition] = Field(
        default_factory=list
    )


class RequirementDecomposer:

    def __init__(self):

        self.llm = LocalLLM()

    def decompose(
        self,
        requirement: Requirement,
    ) -> Requirement:

        prompt = f"""
Convert this procurement requirement into
individually testable conditions.

Requirement:

{requirement.description}

Examples of useful operators:

>=
>
<=
<
=
contains
exists
valid_until

Do not create conditions not explicitly stated.
"""

        result = self.llm.structured(
            system=(
                "Convert procurement obligations "
                "into machine-testable conditions."
            ),
            prompt=prompt,
            schema=DecompositionResult,
        )

        requirement.conditions = [
            RequirementCondition(
                field=condition.field,
                operator=condition.operator,
                value=condition.value,
                unit=condition.unit,
                description=condition.description,
            )
            for condition in result.conditions
        ]

        return requirement