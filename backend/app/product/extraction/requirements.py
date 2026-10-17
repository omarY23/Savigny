# app/product/extraction/requirements.py

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider

from app.product.grounding import (
    GroundedQuote,
    expand_to_context,
    ground,
    identifier_in_text,
)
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

        if not chunk.text.strip():
            return []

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

8. requirement_type is one of: required, optional,
   conditional. category is one of: administrative,
   financial, legal, technical, security, experience,
   staffing, commercial, delivery, other (use other when
   nothing fits).

9. evidence_anchor must be a short exact quotation from
   the source that contains the substantive requirement.

10. An identifier alone is not sufficient as
   evidence_anchor.

11. Do not use headings alone as requirements.

12. Do not merge unrelated requirements.

13. Return each explicit requirement only once.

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

            grounded = ground(
                raw.evidence_anchor,
                chunk,
            )

            if grounded is None:
                continue

            requirement_id = (
                self._verified_identifier(
                    raw.requirement_id,
                    grounded,
                    chunk,
                )
            )

            condition = None

            if raw.condition:

                condition = (
                    RequirementCondition(
                        label=(
                            raw.condition.strip()
                        ),
                        operator="present",
                    )
                )

            requirements.append(
                Requirement(
                    requirement_id=(
                        requirement_id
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
                            **grounded.source.model_dump()
                        )
                    ],
                )
            )

        return requirements

    @staticmethod
    def _verified_identifier(
        requirement_id: str | None,
        grounded: GroundedQuote,
        chunk: DocumentChunk,
    ) -> str | None:
        """
        Keep a model-supplied requirement id only when the
        statement it was taken from actually contains it:
        the anchor's sentence/line or the source block(s)
        the anchor lies in. An id that exists only
        elsewhere in the chunk belongs to another
        requirement.
        """

        if not requirement_id or not requirement_id.strip():
            return None

        requirement_id = requirement_id.strip()

        context = expand_to_context(
            chunk.text,
            grounded.span,
        )

        regions = [
            chunk.text[
                context.start:context.end
            ]
        ]

        regions.extend(
            chunk.text[
                block.start:block.end
            ]
            for block in chunk.block_spans
            if block.block_id
            in grounded.source.block_ids
        )

        if any(
            identifier_in_text(
                requirement_id,
                region,
            )
            for region in regions
        ):
            return requirement_id

        return None