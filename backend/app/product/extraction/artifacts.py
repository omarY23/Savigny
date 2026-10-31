# app/product/extraction/artifacts.py

"""
Required-submission (artifact) extraction.

Two LLM passes per chunk:

1. A fast model proposes candidates generously.
2. A stronger model reviews every candidate against the
   semantic rule and rejects ordinary requirements.

Deterministic code then grounds each accepted candidate in
the source (evidence, identifiers, names) before it becomes
a RequiredArtifact.

Semantic rule: an artifact is a separately identifiable
thing that the bidder is explicitly required, optionally
requested, or conditionally required to submit, provide or
deliver.
"""

import json

from app.documents.models import (
    DocumentChunk,
)

from app.llm.base import (
    LLMProvider,
)

from app.product.grounding import (
    ground,
)
from app.product.models.artifacts import (
    ArtifactDecisionBatch,
    ArtifactExtraction,
    RawArtifact,
    RequiredArtifact,
)
from app.product.normalization.artifacts import (
    normalize_artifact,
    source_name,
)


CANDIDATE_SYSTEM_PROMPT = """
You identify candidate bidder submissions in procurement
text.

Use only the supplied source. Do not invent artifacts.

Return output exactly matching the supplied schema.
"""


CANDIDATE_PROMPT = """
Identify every possible ARTIFACT in the source text.

An artifact is a separately identifiable thing that the
bidder is explicitly required, optionally requested, or
conditionally required to submit, provide or deliver.

It is an object that can be handed over on its own: a
form, declaration, certificate, evidence document, report,
plan, questionnaire, price schedule, list, profile,
agreement, schedule or any comparable separate item.
These are illustrations, not a closed list: judge the
object, not its name.

For each candidate return:

artifact_id
    The identifier of the artifact itself when the source
    gives one (e.g. a form number). Never a requirement,
    clause, section, page or paragraph number. Else null.

identity_anchor
    Exact quotation that associates the artifact identifier with its name.
    This can be a heading or table row different from the delivery sentence.
    Null if no identifier is established.

source_requirement_id
    The identifier of the requirement/clause that demands
    the artifact, when explicitly present. Else null.

name
    The artifact's name exactly as written in the source,
    in the source language. Do not translate.

artifact_type
    form, declaration, certificate, evidence, report,
    plan, questionnaire, price_schedule, list, profile,
    agreement, schedule or other.

delivery_stage
    bid_submission              with the bid
    conditional_bid_submission  with the bid, if a
                                condition applies
    post_award                  after award / during the
                                contract
    on_request                  only when requested
    unspecified                 timing is not established by the source

requirement_type
    required, optional or conditional.

condition
    For conditional artifacts: the condition as stated.
    Else null.

evidence_anchor
    A short exact substring of the source that states the
    artifact must or may be provided (or the table row
    listing it). Copy it character for character.

signature_anchor
    Exact source quote explicitly requiring this artifact to be signed.
    Otherwise null. Do not assume every form needs a signature.

Rules:

1. Extract only candidates supported by the source text.
2. Do not translate, shorten or reconstruct names.
3. When one statement covers several identified
   artifacts, return one candidate per artifact.
4. Return each artifact once per statement.
5. name is a concise noun phrase naming the deliverable, never the whole
   obligation sentence. A duty to name a person or subcontractor is not a
   document unless the source explicitly requests a separate list/form.
6. An appendix inventory lists documents supplied by the authority. Do not
   treat specifications, sample APIs or contract terms as bidder submissions
   unless the source explicitly requires bidders to return/complete them.

If no possible artifact exists return:

{{"artifacts": []}}

TEXT:

{text}
"""


REVIEW_SYSTEM_PROMPT = """
You are a conservative semantic reviewer.

Decide whether each candidate is genuinely a separately
deliverable bidder artifact. Reject ordinary requirements.

Do not invent artifacts or information.

Return output exactly matching the supplied schema.
"""


REVIEW_PROMPT = """
Review every proposed candidate.

A valid artifact satisfies BOTH conditions:

1. It is a separately identifiable item that can be
   handed over on its own.

2. The source states that the bidder must, may, or under
   a condition must submit, provide, deliver, complete,
   sign, present or return that item.

Distinguish carefully:

REQUIREMENT: something that must be true, supported,
configured, performed, possessed, maintained, achieved or
complied with.

ARTIFACT: a distinct item that is itself handed over.

Reject candidates that are merely:

- capabilities, technical, security, architecture,
  performance or operational requirements
- system behaviour
- staffing requirements, people or roles
- experience criteria or qualification properties
- actions or processes
- dates or deadlines
- headings, captions or labels
- contractual obligations
- facts or values
- authority-provided appendices without an explicit bidder return duty

An artifact identifier alone does not make something a form. Only classify
as form/questionnaire when the bidder must complete or return that template.
Correct sentence-length names to the actual deliverable's noun phrase.
Keep operational reports, acceptance records and plans after award at
post_award; do not assume they must accompany the bid.

Concepts such as documentation, proof, reporting,
recording, support, demonstration or availability do not
by themselves prove that a separate artifact exists. Judge
the actual object described by the evidence.

If valid, you may correct name, artifact_type and
delivery_stage. A corrected name must be copied from the
source.

Return exactly one decision for every candidate_index.

CANDIDATES:

{candidates}

SOURCE:

{text}
"""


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

        return (
            self.extractor_llm
            .structured(
                system=CANDIDATE_SYSTEM_PROMPT,
                prompt=CANDIDATE_PROMPT.format(
                    text=chunk.text,
                ),
                schema=ArtifactExtraction,
                strict_schema=True,
            )
        )

    # =====================================================
    # Semantic review
    # =====================================================

    def _review_candidates(
        self,
        candidates: list[RawArtifact],
        chunk: DocumentChunk,
    ) -> ArtifactDecisionBatch:

        if not candidates:
            return ArtifactDecisionBatch()

        serialized = json.dumps(
            [
                {
                    "candidate_index": index,
                    **candidate.model_dump(),
                }
                for index, candidate in enumerate(
                    candidates
                )
            ],
            ensure_ascii=False,
            indent=2,
        )

        return (
            self.reviewer_llm
            .structured(
                system=REVIEW_SYSTEM_PROMPT,
                prompt=REVIEW_PROMPT.format(
                    candidates=serialized,
                    text=chunk.text,
                ),
                schema=ArtifactDecisionBatch,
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

        if not chunk.text.strip():
            return []

        extraction = (
            self._extract_candidates(
                chunk
            )
        )

        # Ungrounded candidates are dropped before review:
        # they could never become artifacts, and reviewing
        # them only costs strong-model time.
        candidates = [
            candidate
            for candidate in extraction.artifacts
            if ground(
                candidate.evidence_anchor,
                chunk,
            )
            is not None
        ]

        if not candidates:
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

        for index, candidate in enumerate(
            candidates
        ):

            decision = decision_map.get(
                index
            )

            # Conservative: an unreviewed candidate is not
            # accepted.
            if (
                decision is None
                or not decision.is_artifact
            ):
                continue

            accepted = candidate.model_copy()

            if decision.corrected_name:

                corrected = source_name(
                    decision.corrected_name,
                    chunk,
                )

                # Only accept a renamed artifact when the
                # new name is actually in the source.
                if (
                    corrected
                    and ground(
                        corrected,
                        chunk,
                    )
                    is not None
                ):
                    accepted.name = corrected

            if (
                decision
                .corrected_artifact_type
                is not None
            ):
                accepted.artifact_type = (
                    decision
                    .corrected_artifact_type
                )

            if (
                decision
                .corrected_delivery_stage
                is not None
            ):
                accepted.delivery_stage = (
                    decision
                    .corrected_delivery_stage
                )

            normalized = normalize_artifact(
                accepted,
                chunk=chunk,
            )

            if normalized is not None:
                results.append(
                    normalized
                )

        return results
