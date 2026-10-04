# app/product/extraction/artifacts.py

import json

from app.documents.models import (
    DocumentChunk,
)

from app.llm.base import (
    LLMProvider,
)

from app.product.models.artifacts import (
    ArtifactDecisionBatch,
    ArtifactExtraction,
    RequiredArtifact,
)

from app.product.normalization.artifacts import (
    normalize_artifact,
)


class ArtifactExtractor:

    def __init__(
        self,
        *,
        extractor_llm: LLMProvider,
        reviewer_llm: LLMProvider,
    ):

        self.extractor_llm = (
            extractor_llm
        )

        self.reviewer_llm = (
            reviewer_llm
        )

    # =====================================================
    # Candidate extraction
    # =====================================================

    def _extract_candidates(
        self,
        chunk: DocumentChunk,
    ) -> ArtifactExtraction:

        prompt = f"""
Identify possible concrete bidder-provided artifacts.

An artifact is a distinct identifiable item that can
exist separately from the underlying requirement,
system, service, person, capability, action or process.

Possible artifacts may include documents, declarations,
certificates, evidence items, reports, plans,
questionnaires, schedules, lists, profiles, agreements,
or other separately deliverable items.

Rules:

1. Extract only candidates supported by source text.

2. Do not invent artifacts.

3. artifact_id is only an identifier belonging to the
   artifact itself.

4. Never use a requirement, clause, section, paragraph
   or source identifier as artifact_id.

5. source_requirement_id may contain the source
   requirement identifier if explicitly present.

6. name describes the possible artifact itself.

7. evidence_anchor must be a short exact substring
   copied directly from the source.

8. Keep evidence_anchor small.

9. Do not translate or reconstruct names.

10. If no possible artifact exists return:

{{"artifacts": []}}

TEXT:

{chunk.text}
"""

        return (
            self.extractor_llm
            .structured(
                system="""
Identify candidate separately deliverable artifacts
from procurement text.

Be conservative and use only the supplied source.

Do not invent artifacts.

Return output exactly matching the supplied schema.
""",
                prompt=prompt,
                schema=ArtifactExtraction,
                strict_schema=True,
            )
        )

    # =====================================================
    # Semantic review
    # =====================================================

    def _review_candidates(
        self,
        extraction: ArtifactExtraction,
        chunk: DocumentChunk,
    ) -> ArtifactDecisionBatch:

        if not extraction.artifacts:

            return ArtifactDecisionBatch(
                decisions=[]
            )

        candidate_data = []

        for index, artifact in enumerate(
            extraction.artifacts
        ):

            candidate_data.append(
                {
                    "candidate_index": (
                        index
                    ),
                    "artifact_id": (
                        artifact
                        .artifact_id
                    ),
                    "source_requirement_id": (
                        artifact
                        .source_requirement_id
                    ),
                    "name": (
                        artifact.name
                    ),
                    "artifact_type": (
                        artifact
                        .artifact_type
                    ),
                    "delivery_stage": (
                        artifact
                        .delivery_stage
                    ),
                    "requirement_type": (
                        artifact
                        .requirement_type
                    ),
                    "condition": (
                        artifact.condition
                    ),
                    "evidence_anchor": (
                        artifact
                        .evidence_anchor
                    ),
                }
            )

        serialized = json.dumps(
            candidate_data,
            ensure_ascii=False,
            indent=2,
        )

        prompt = f"""
Review every proposed candidate.

A valid artifact must satisfy BOTH conditions:

1. It exists as a separately identifiable item.

2. The source supports that the bidder provides,
   submits, delivers, completes, signs, presents,
   returns, or otherwise transfers that separate item.

Distinguish carefully between:

REQUIREMENT:
something that must be true, supported, configured,
performed, possessed, maintained, achieved or complied
with.

ARTIFACT:
a distinct item that can be separately delivered.

Reject candidates that are merely:

- capabilities
- technical requirements
- security requirements
- architectural properties
- performance requirements
- system behavior
- operational requirements
- staffing requirements
- people or roles
- experience criteria
- qualification properties
- actions or processes
- dates or deadlines
- headings or labels
- contractual obligations
- facts or values

The presence of concepts like documentation, proof,
reporting, recording, support, demonstration or
availability does not by itself prove that a separate
artifact exists.

Judge the actual object described by the evidence.

If valid, you may correct:

- name
- artifact_type
- delivery_stage

Do not invent information.

Return exactly one decision for every candidate_index.

CANDIDATES:

{serialized}

SOURCE:

{chunk.text}
"""

        return (
            self.reviewer_llm
            .structured(
                system="""
You are a conservative semantic reviewer.

Determine whether each candidate is genuinely a
separately deliverable bidder artifact.

Reject ordinary requirements.

Do not invent artifacts.

Return output exactly matching the supplied schema.
""",
                prompt=prompt,
                schema=(
                    ArtifactDecisionBatch
                ),
                strict_schema=True,
            )
        )

    # =====================================================
    # Public API
    # =====================================================

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[RequiredArtifact]:

        candidates = (
            self._extract_candidates(
                chunk
            )
        )

        if not candidates.artifacts:
            return []

        decisions = (
            self._review_candidates(
                candidates,
                chunk,
            )
        )

        decision_map = {
            decision.candidate_index:
                decision
            for decision
            in decisions.decisions
        }

        results: list[
            RequiredArtifact
        ] = []

        for index, raw in enumerate(
            candidates.artifacts
        ):

            decision = (
                decision_map.get(
                    index
                )
            )

            if decision is None:
                continue

            if not decision.is_artifact:
                continue

            if decision.corrected_name:

                raw.name = (
                    decision
                    .corrected_name
                )

            if (
                decision
                .corrected_artifact_type
                is not None
            ):

                raw.artifact_type = (
                    decision
                    .corrected_artifact_type
                )

            if (
                decision
                .corrected_delivery_stage
                is not None
            ):

                raw.delivery_stage = (
                    decision
                    .corrected_delivery_stage
                )

            normalized = (
                normalize_artifact(
                    raw,
                    chunk=chunk,
                )
            )

            if normalized is not None:

                results.append(
                    normalized
                )

        return results