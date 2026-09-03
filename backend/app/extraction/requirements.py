from uuid import uuid4

from pydantic import BaseModel, Field

from app.core.enums import (
    RequirementCategory,
    RequirementType,
)
from app.llm.ollama_client import LocalLLM
from app.models.document import DocumentChunk
from app.models.requirement import (
    Requirement,
    RequirementCondition,
    RequirementSource,
)


class RawCondition(BaseModel):
    field: str
    operator: str | None = None
    value: str | float | int | None = None
    unit: str | None = None


class RawRequirement(BaseModel):
    title: str
    description: str
    requirement_type: RequirementType
    category: RequirementCategory
    required_document: str | None = None
    source_quote: str

    conditions: list[RawCondition] = Field(
        default_factory=list
    )


class RequirementExtraction(BaseModel):
    requirements: list[RawRequirement] = Field(
        default_factory=list
    )


class RequirementExtractor:

    def __init__(self):
        self.llm = LocalLLM()

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[Requirement]:

        prompt = f"""
Extract bidder requirements from the following
German public tender text.

This text is one chunk of a larger tender.

Important rules:

1. Only extract requirements explicitly supported
   by THIS chunk.

2. Do not invent legal obligations.

3. Separate different obligations into separate
   requirements.

4. Determine whether each requirement is:
   mandatory, optional or unclear.

5. Keep titles short.

6. Keep descriptions concise.

7. Keep the supporting quotation short and exact.

8. Do not summarize the entire document.

9. For each requirement, extract machine-testable
   conditions when explicitly stated.

Examples:

"mindestens drei Referenzen"
- field: reference_count
- operator: >=
- value: 3

"Jahresumsatz mindestens 5 Mio. EUR"
- field: annual_turnover
- operator: >=
- value: 5000000
- unit: EUR

"Zertifikat muss bis 31.12.2027 gültig sein"
- field: certificate_expiry
- operator: valid_until
- value: 2027-12-31

"ISO 27001 Zertifikat muss vorliegen"
- field: iso_27001_certificate
- operator: exists

Useful operators:

>=
>
<=
<
=
exists
contains
valid_until

Do not invent values, dates, operators or conditions.

If a requirement cannot reasonably be converted
into a machine-testable condition, return:

"conditions": []

TEXT:

{chunk.text}
"""

        result = self.llm.structured(
            system="""
You are a procurement requirement extraction system.

Extract factual bidder requirements from procurement
documents.

Do not provide legal advice.
Do not invent facts.

Return JSON in exactly this structure:

{
  "requirements": [
    {
      "title": "short title",
      "description": "short factual description",
      "requirement_type": "mandatory",
      "category": "technical",
      "required_document": null,
      "source_quote": "short exact quote",
      "conditions": [
        {
          "field": "field_name",
          "operator": ">=",
          "value": 3,
          "unit": null
        }
      ]
    }
  ]
}

Allowed requirement_type values:

mandatory
optional
unclear

Allowed category values:

eligibility
technical
financial
legal
administrative
certificate
reference
declaration
pricing
submission
other

If there is no machine-testable condition:

"conditions": []

Do not include condition descriptions.
Do not include markdown.
Do not include explanations outside the JSON.
""",
            prompt=prompt,
            schema=RequirementExtraction,
        )

        requirements = []

        for raw in result.requirements:

            conditions = [
                RequirementCondition(
                    field=condition.field,
                    operator=condition.operator,
                    value=condition.value,
                    unit=condition.unit,

                    # RequirementCondition still expects
                    # a description in your model.
                    # We generate a lightweight local one
                    # instead of making the LLM output it.
                    description=(
                        f"{condition.field} "
                        f"{condition.operator or ''} "
                        f"{condition.value or ''} "
                        f"{condition.unit or ''}"
                    ).strip(),
                )
                for condition in raw.conditions
            ]

            requirement = Requirement(
                id=str(uuid4()),
                title=raw.title,
                description=raw.description,
                requirement_type=raw.requirement_type,
                category=raw.category,
                required_document=raw.required_document,

                conditions=conditions,

                sources=[
                    RequirementSource(
                        document_id=chunk.document_id,
                        filename=chunk.filename,
                        page=chunk.page,
                        section=chunk.section,
                        quote=raw.source_quote,
                    )
                ],
            )

            requirements.append(
                requirement
            )

        return requirements