# app/product/extraction/decomposition.py

import json

from pydantic import BaseModel, Field

from app.llm.base import LLMProvider
from app.product.models.requirements import (
    Requirement,
    RequirementCondition,
)


class DecompositionItem(BaseModel):
    requirement_index: int

    conditions: list[RequirementCondition] = Field(
        default_factory=list
    )


class DecompositionBatch(BaseModel):
    items: list[DecompositionItem] = Field(
        default_factory=list
    )


PROMPT_TEMPLATE = """
Decompose each procurement requirement into the
smallest atomic, independently verifiable
sub-obligations.

A good decomposition lets the system check each
sub-obligation separately (presence, numeric
threshold, date window, exact match, etc.).

For each requirement_index return one
DecompositionItem with a list of conditions.

Each condition has:

- label: a short verifiable statement of the
  sub-obligation, in the language of the requirement.

- operator: one of {operators}.
  - present: the item/information must be
    provided.
  - gte / lte / gt / lt: a numeric or quantity
    threshold.
  - equals: an exact match.
  - between: a value within a range.
  - within: a time window (e.g. within last
    5 years).

- expected_value: the threshold or value as a
  string, or "" for "present" checks. It must be a
  value stated in the requirement.

- check_type: one of "presence", "numeric",
  "certificate", "consistency".
  - presence: the item/information must exist.
  - numeric: a numeric threshold comparison.
  - certificate: a certificate validity date
    comparison.
  - consistency: cross-document value agreement
    (reserved).

- field_name: when check_type is numeric or
  certificate, the snake_case name of the
  extracted field this condition is checked
  against, or "" otherwise. Use a stable
  vocabulary: annual_revenue, employees,
  company_name, vat_id, insurance_amount,
  cert_expiry, reference_count,
  reference_min_value,
  reference_max_age_years,
  reference_public_sector.

Rules:

1. Use only the supplied requirement text. Never add a
   threshold, value or obligation that the requirement
   does not state.

2. Break compound obligations ("X, Y and Z")
   into separate conditions.

3. A simple requirement may yield a single
   "present" condition, or no conditions if
   nothing is independently verifiable.

4. Keep labels short and checkable.

5. Return one item per requirement_index, in
   order.

Example input:

  requirement_index 0: "Submit three references for
  comparable public-sector projects completed within
  the previous five years, each with a project value
  of at least EUR 500,000, including project duration
  and a customer contact person."

Example output (every value comes from the input):

  requirement_index 0, conditions:
  - label "At least 3 references", check_type
    "numeric", field_name "reference_count",
    operator "gte", expected_value "3"
  - label "Each reference within last 5 years",
    check_type "numeric", field_name
    "reference_max_age_years", operator "within",
    expected_value "5"
  - label "Project value at least EUR 500,000",
    check_type "numeric", field_name
    "reference_min_value", operator "gte",
    expected_value "500000"
  - label "Public sector customer", check_type
    "presence", field_name
    "reference_public_sector", operator
    "present", expected_value ""
  - label "Project duration provided",
    check_type "presence", field_name "",
    operator "present", expected_value ""
  - label "Customer contact person provided",
    check_type "presence", field_name "",
    operator "present", expected_value ""

REQUIREMENTS:

{requirements}
"""


SYSTEM_PROMPT = """
You decompose procurement requirements into
atomic verifiable checks.

Use only the supplied requirement text.

Return output exactly matching the supplied
schema.
"""


class RequirementDecomposer:
    """Breaks a requirement into atomic, independently verifiable sub-checks.

    A single tender paragraph often bundles several obligations. Instead of
    storing one vague requirement, the decomposer emits one or more
    RequirementCondition entries (label + operator + expected_value) that the
    system can check separately. These map 1:1 to Person 2's
    RequirementCondition rows via the contract mapper.

    Requirements are sent in batches (one LLM call per batch) so a whole
    deduplicated tender can be decomposed without exceeding the model's
    context window.
    """

    OPERATORS = (
        "present",
        "gte",
        "lte",
        "gt",
        "lt",
        "equals",
        "between",
        "within",
    )

    def __init__(
        self,
        llm: LLMProvider,
        *,
        batch_size: int = 12,
    ):

        if batch_size <= 0:
            raise ValueError(
                "batch_size must be > 0"
            )

        self.llm = llm

        self.batch_size = batch_size

    def _decompose_batch(
        self,
        requirements: list[Requirement],
    ) -> list[list[RequirementCondition]]:

        serialized = []

        for index, requirement in enumerate(
            requirements
        ):

            quote = (
                requirement.sources[0].quote
                if requirement.sources
                else ""
            )

            serialized.append(
                {
                    "requirement_index": index,
                    "title": requirement.title,
                    "description": requirement.description,
                    "evidence": quote,
                }
            )

        prompt = PROMPT_TEMPLATE.format(
            operators=self.OPERATORS,
            requirements=json.dumps(
                serialized,
                ensure_ascii=False,
                indent=2,
            ),
        )

        result = self.llm.structured(
            system=SYSTEM_PROMPT,
            prompt=prompt,
            schema=DecompositionBatch,
            strict_schema=True,
        )

        by_index: dict[
            int,
            list[RequirementCondition],
        ] = {}

        for item in result.items:

            # Ignore indices the model invented.
            if not 0 <= item.requirement_index < len(
                requirements
            ):
                continue

            by_index[item.requirement_index] = list(
                item.conditions
            )

        return [
            by_index.get(index, [])
            for index in range(
                len(requirements)
            )
        ]

    def decompose(
        self,
        requirements: list[Requirement],
    ) -> list[list[RequirementCondition]]:
        """
        Return one condition list per requirement, aligned
        with the input order.
        """

        if not requirements:
            return []

        results: list[
            list[RequirementCondition]
        ] = []

        for start in range(
            0,
            len(requirements),
            self.batch_size,
        ):

            results.extend(
                self._decompose_batch(
                    requirements[
                        start:start + self.batch_size
                    ]
                )
            )

        return results
