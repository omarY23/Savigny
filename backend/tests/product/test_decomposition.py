# tests/product/test_decomposition.py

from app.llm.base import LLMProvider
from app.product.extraction.decomposition import (
    DecompositionBatch,
    DecompositionItem,
    RequirementDecomposer,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCategory,
    RequirementCondition,
    RequirementSource,
    RequirementType,
)


class FakeLLM(LLMProvider):
    def __init__(self, response):
        self._response = response

    def structured(
        self,
        *,
        system,
        prompt,
        schema,
        strict_schema=False,
        max_retries=None,
    ):
        return self._response

    @property
    def provider_name(self):
        return "fake"

    @property
    def model_name(self):
        return "fake"

    @property
    def is_external(self):
        return False


def _requirement(title, description, quote):
    return Requirement(
        requirement_id=None,
        title=title,
        description=description,
        requirement_type=RequirementType.REQUIRED,
        category=RequirementCategory.EXPERIENCE,
        sources=[
            RequirementSource(
                page=24,
                block_ids=[],
                quote=quote,
            )
        ],
    )


def test_decompose_assigns_conditions_per_requirement() -> None:
    references = _requirement(
        "Project references",
        "Submit three comparable public-sector projects completed within five years, including project value, duration and a customer contact person.",
        "Submit three comparable public-sector projects completed within five years.",
    )
    insurance = _requirement(
        "Liability insurance",
        "Provide professional liability insurance valid through the contract period.",
        "Provide professional liability insurance.",
    )

    batch = DecompositionBatch(
        items=[
            DecompositionItem(
                requirement_index=0,
                conditions=[
                    RequirementCondition(label="At least 3 references", operator="gte", expected_value="3"),
                    RequirementCondition(label="Each reference within last 5 years", operator="within", expected_value="5 years"),
                    RequirementCondition(label="Project value provided", operator="present", expected_value=""),
                    RequirementCondition(label="Project duration provided", operator="present", expected_value=""),
                    RequirementCondition(label="Customer contact person provided", operator="present", expected_value=""),
                ],
            ),
            DecompositionItem(
                requirement_index=1,
                conditions=[
                    RequirementCondition(label="Insurance policy provided", operator="present", expected_value=""),
                    RequirementCondition(label="Coverage valid through contract period", operator="present", expected_value=""),
                ],
            ),
        ]
    )

    decomposer = RequirementDecomposer(llm=FakeLLM(batch))
    result = decomposer.decompose([references, insurance])

    assert len(result) == 2
    assert len(result[0]) == 5
    assert result[0][0].label == "At least 3 references"
    assert result[0][0].operator == "gte"
    assert result[0][0].expected_value == "3"
    assert result[0][1].operator == "within"
    assert result[0][1].expected_value == "5 years"
    assert len(result[1]) == 2
    assert result[1][0].label == "Insurance policy provided"
    assert result[1][1].label == "Coverage valid through contract period"


def test_decompose_empty_requirements_returns_empty_without_calling_llm() -> None:
    decomposer = RequirementDecomposer(llm=FakeLLM(None))
    assert decomposer.decompose([]) == []


def test_decompose_missing_index_defaults_to_empty() -> None:
    requirement = _requirement("X", "Y", "Y")
    batch = DecompositionBatch(items=[])
    decomposer = RequirementDecomposer(llm=FakeLLM(batch))
    result = decomposer.decompose([requirement])
    assert result == [[]]


def test_decompose_preserves_input_order() -> None:
    r1 = _requirement("A", "desc a", "quote a")
    r2 = _requirement("B", "desc b", "quote b")
    r3 = _requirement("C", "desc c", "quote c")
    batch = DecompositionBatch(
        items=[
            DecompositionItem(requirement_index=2, conditions=[RequirementCondition(label="c-check", operator="present", expected_value="")]),
            DecompositionItem(requirement_index=0, conditions=[RequirementCondition(label="a-check", operator="present", expected_value="")]),
        ]
    )
    decomposer = RequirementDecomposer(llm=FakeLLM(batch))
    result = decomposer.decompose([r1, r2, r3])

    assert len(result) == 3
    assert len(result[0]) == 1
    assert result[0][0].label == "a-check"
    assert result[1] == []
    assert len(result[2]) == 1
    assert result[2][0].label == "c-check"
