# app/product/extraction/requirements.py

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider

from app.product.models.requirements import (
    RawRequirement,
    Requirement,
    RequirementCondition,
    RequirementExtraction,
    RequirementSource,
)


class RequirementExtractor:

    def __init__(
        self,
        llm: LLMProvider,
    ):
        self.llm = llm

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[Requirement]:

        prompt = f"""
Extract procurement requirements explicitly present
in the supplied text.

A requirement is an obligation, qualification,
constraint, condition, capability, submission duty,
commercial rule, technical requirement, legal rule,
security rule, staffing rule, or other requirement
that applies to the bidder, solution, service, or
resulting contract.

Rules:

1. Extract only requirements explicitly supported by
   the source.

2. Do not invent missing requirements.

3. Preserve an explicit requirement identifier in
   requirement_id when one is present.

4. requirement_id must contain only the identifier
   belonging to that requirement.

5. title must be a short concise label for the
   requirement, not a copy of the whole sentence.

6. description must preserve the substantive meaning
   of the requirement.

7. required_document must only be populated when the
   source explicitly requires a distinct document or
   deliverable artifact.

8. evidence_anchor must be a short exact quotation from
   the source that contains the substantive requirement.

9. An identifier alone is not sufficient as
   evidence_anchor.

10. Do not use headings alone as requirements.

11. Do not merge unrelated requirements.

12. Return each explicit requirement only once.

If none exist return:

{{"requirements": []}}

TEXT:

{chunk.text}
"""

        result = self.llm.structured(
            system="""
You extract procurement requirements.

Use only the supplied source text.

Do not invent facts.

Return output exactly matching the supplied schema.
""",
            prompt=prompt,
            schema=RequirementExtraction,
            strict_schema=True,
        )

        requirements: list[
            Requirement
        ] = []

        for raw in result.requirements:

            anchor = (
                raw.evidence_anchor
                or ""
            ).strip()

            if not anchor:
                continue

            if (
                anchor.casefold()
                not in
                chunk.text.casefold()
            ):
                continue

            condition = None

            if raw.condition:

                condition = (
                    RequirementCondition(
                        description=(
                            raw.condition.strip()
                        )
                    )
                )

            requirements.append(
                Requirement(
                    requirement_id=(
                        raw.requirement_id
                    ),
                    title=raw.title.strip(),
                    description=(
                        raw.description.strip()
                    ),
                    requirement_type=(
                        raw.requirement_type
                    ),
                    category=(
                        raw.category
                    ),
                    required_document=(
                        raw.required_document
                    ),
                    condition=condition,
                    sources=[
                        RequirementSource(
                            page=chunk.page,
                            block_ids=(
                                chunk.block_ids
                            ),
                            quote=anchor,
                        )
                    ],
                )
            )

        return requirements