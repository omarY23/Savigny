# app/product/extraction/requirements.py

import logging
import re

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider

from app.product.grounding import (
    GroundedQuote,
    expand_to_context,
    ground,
    identifier_in_text,
    TextSpan,
    source_for_span,
    normalize_identifier,
)
from app.product.models.requirements import (
    RawRequirement,
    Requirement,
    RequirementCondition,
    RequirementExtraction,
    RequirementSource,
    RequirementType,
    RequirementCategory,
)


logger = logging.getLogger(__name__)

# Only explicitly labelled obligations qualify for deterministic recovery.
# An arbitrary identifier, heading, or appendix reference is not a requirement.
_LABELLED = re.compile(
    r"(?<!\w)(?P<id>[A-Z]{1,8}[-.]?\d{2,})\s*[-–—:]\s*"
    r"(?P<level>MUSS|SOLL|KANN|MUST|SHOULD|MAY)\s*:\s*"
)


def labelled_requirements(chunk: DocumentChunk) -> dict:
    matches = list(_LABELLED.finditer(chunk.text))
    result = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(chunk.text)
        paragraph_end = chunk.text.find("\n\n", match.end(), end)
        # PDF layout can split one sentence into several text blocks. A
        # block separator alone must not truncate the rest of an obligation.
        while paragraph_end >= 0 and not re.search(
            r'[.!?]["”»)]?$', chunk.text[match.end():paragraph_end].rstrip()
        ):
            following = chunk.text.find("\n\n", paragraph_end + 2, end)
            paragraph_end = following
        if paragraph_end >= 0:
            end = paragraph_end
        body = chunk.text[match.end():end].strip()
        if not body:
            continue
        end = match.end() + len(chunk.text[match.end():end].rstrip())
        span = TextSpan(match.start(), end)
        result[normalize_identifier(match['id'])] = (
            match['id'], body,
            RequirementType.REQUIRED if match['level'] in {"MUSS", "MUST"}
            else RequirementType.OPTIONAL,
            source_for_span(chunk, span),
            span,
        )
    return result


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

14. Write titles and descriptions in the source language. Preserve all
    numbers, exceptions, alternatives and conditions. Do not expand acronyms.
    Copy evidence exactly, preserving the source's spelling and typography.

15. scope describes what is being required, independently of category:
    bid_submission: preparing/submitting the offer, its documents and procedure;
    eligibility: qualifications the bidder/company/team must already meet;
    solution: capabilities or properties of the proposed system/service;
    contract_delivery: actions/deliverables after award or during operation;
    unspecified: the source does not establish which applies.
    A project plan after award is contract_delivery, not a bid upload.

16. Financial evidence, turnover, creditworthiness and insurance belong to
    financial. A duty to provide evidence does not automatically make it
    administrative. A table or appendix listing supplied tender documents is
    not by itself an obligation for the bidder to return them.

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

        return self.normalize(result, chunk)

    def normalize(self, result: RequirementExtraction, chunk: DocumentChunk,
                  *, recover_labelled: bool = True) -> list[Requirement]:
        requirements: list[
            Requirement
        ] = []

        labelled = labelled_requirements(chunk)
        recovered_ids = set()

        for raw in result.requirements:

            grounded = ground(raw.evidence_anchor, chunk)
            explicit = labelled.get(normalize_identifier(raw.requirement_id))
            if grounded is not None:
                # The quote, rather than a model-supplied id, determines which
                # clause supplied this item. Never transfer a neighbouring id.
                explicit = next((item for item in labelled.values()
                                 if item[4].contains(grounded.span)), None)
            if explicit is not None:
                requirement_id, description, requirement_type, source, _ = explicit
                if normalize_identifier(requirement_id) in recovered_ids:
                    continue
                recovered_ids.add(normalize_identifier(requirement_id))
                requirements.append(Requirement(
                    requirement_id=requirement_id,
                    title=raw.title.strip(),
                    description=" ".join(description.split()),
                    requirement_type=requirement_type,
                    category=raw.category,
                    scope=raw.scope,
                    required_document=raw.required_document,
                    condition=RequirementCondition(label=raw.condition.strip()) if raw.condition else None,
                    sources=[RequirementSource(**source.model_dump())],
                ))
                continue

            if grounded is None:
                logger.warning("Rejected requirement with ungrounded evidence: id=%s", raw.requirement_id)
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
                    scope=raw.scope,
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

        for key, (identifier, body, level, source, _) in labelled.items():
            if not recover_labelled:
                break
            if key in recovered_ids:
                continue
            logger.warning("Recovered explicit requirement omitted by model: id=%s", identifier)
            requirements.append(Requirement(
                requirement_id=identifier,
                title=identifier,
                description=" ".join(body.split()),
                requirement_type=level,
                category=RequirementCategory.OTHER,
                sources=[RequirementSource(**source.model_dump())],
            ))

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
