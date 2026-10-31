"""Evidence-backed semantic review across extraction units.

Models interpret meaning; Python validates references, preserves source text,
and carries logical relationships without document-specific lookup rules.
"""

import hashlib
import json
import logging

from pydantic import BaseModel, Field, PrivateAttr, create_model, conlist
from typing import get_args, Literal

from app.documents.models import DocumentChunk, ChunkBlockSpan
from app.product.grounding import ground, fold, identifier_in_text, normalize_identifier, TextSpan, source_for_span
from app.product.models.artifacts import DeliveryStage, ArtifactRequirementType
from app.product.models.requirements import (
    RequirementScope, RequirementCategory, RawRequirement, RequirementExtraction,
)
from app.product.models.deadlines import RawTenderDeadline, DeadlineType
from app.product.models.sources import merge_sources
from app.llm.providers.api import StructuredOutputError, RequestTooLargeError

logger = logging.getLogger(__name__)


class ReviewValidationError(ValueError):
    """Semantic repair failed; retry only a smaller review scope."""


class RequirementDecision(BaseModel):
    index: int
    scope: RequirementScope = Field(description=(
        "Classify the indexed requirement's text: bid_submission = preparing or submitting an offer; "
        "eligibility = qualifications of the bidding organisation or its people; "
        "solution = properties/capabilities of the offered system or service; "
        "contract_delivery = work, duties or outcomes performed during the awarded contract; "
        "unspecified = the requirement's purpose cannot be established. Context does not replace the indexed text."
    ))
    category: RequirementCategory = Field(description="Subject matter of the indexed requirement, independently of its lifecycle scope.")
    duplicate_of: int | None = None
    description: str | None = None


class CoverageRequirement(RawRequirement):
    evidence_anchor: str = ""
    evidence_indices: list[int] = Field(min_length=1, description="Indices of source units establishing this obligation, including its table subject.")


class CoverageDeadline(RawTenderDeadline):
    source_quote: str = ""
    evidence_indices: list[int] = Field(min_length=1, description="Indices of source units establishing the timing rule.")


class RequirementReview(BaseModel):
    decisions: list[RequirementDecision] = Field(default_factory=list)
    additional_requirements: list[CoverageRequirement] = Field(default_factory=list)
    deadlines: list[CoverageDeadline] = Field(default_factory=list)


class ArtifactResolution(BaseModel):
    _review_warning: str = PrivateAttr(default="")
    index: int
    canonical_index: int
    identity_anchor: str | None = None
    delivery_stage: DeliveryStage
    stage_anchor: str | None = None
    requirement_type: ArtifactRequirementType
    condition: str | None = None
    requirement_index: int | None = None
    signature_anchors: list[str] = Field(default_factory=list)
    alternative_members: list[int] = Field(default_factory=list)
    alternative_anchor: str | None = None
    identity_units: list[int] = Field(default_factory=list)
    stage_units: list[int] = Field(default_factory=list)
    signature_units: list[int] = Field(default_factory=list)
    alternative_units: list[int] = Field(default_factory=list)
    fields_required: list[str] = Field(default_factory=list)


class ArtifactReview(BaseModel):
    decisions: list[ArtifactResolution] = Field(default_factory=list)


class TemporalDecision(BaseModel):
    index: int
    deadline_type: DeadlineType


class TemporalReview(BaseModel):
    decisions: list[TemporalDecision] = Field(default_factory=list)


def source_chunk(document):
    parts, spans, offset = [], [], 0
    for block in document.blocks:
        if parts:
            offset += 2
        parts.append(block.text)
        spans.append(ChunkBlockSpan(block_id=block.id, page=block.page,
                                    start=offset, end=offset + len(block.text)))
        offset += len(block.text)
    return DocumentChunk(id="document-context", document_id=document.id,
                         text="\n\n".join(parts), pages=sorted({b.page for b in document.blocks}),
                         block_spans=spans, block_ids=[b.id for b in document.blocks])


def page_context(document, pages):
    return "\n\n".join(block.text for block in document.blocks if block.page in pages)


def selected_evidence(indices, source, allowed_pages):
    if not indices or not set(indices) <= set(range(len(source.block_spans))):
        raise ValueError("Coverage evidence referenced an invalid source unit")
    selected = [source.block_spans[index] for index in indices]
    if not all(block.page in allowed_pages for block in selected):
        raise ValueError("Coverage evidence is outside the reviewed pages")
    span = TextSpan(min(block.start for block in selected), max(block.end for block in selected))
    return source_for_span(source, span)


def _decisions(items, expected):
    indices = [item.index for item in items]
    if len(indices) != len(set(indices)) or set(indices) != set(expected):
        raise ValueError("Semantic review returned incomplete or duplicate item references")
    return {item.index: item for item in items}


def identity_components(size, edges, identifiers):
    parents = list(range(size))
    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index
    for left, right in edges:
        left, right = root(left), root(right)
        if left == right:
            continue
        a, b = identifiers[left], identifiers[right]
        if a and b and normalize_identifier(a) != normalize_identifier(b):
            raise ValueError("Identity resolution attempted to merge distinct explicit identifiers")
        if (not a and b) or (bool(a) == bool(b) and right < left):
            left, right = right, left
        parents[right] = left
    return [root(i) for i in range(size)]


def reconcile_deadlines(initial, reviewed, document):
    """A reviewed interpretation replaces the same source expression only."""
    source = source_chunk(document)
    def span(item):
        quote = ground(item.source_quote, source)
        return ground(item.raw_temporal_expression, source, within=quote.span if quote else None)
    reviewed_spans = [span(item) for item in reviewed]
    kept = []
    for item in initial:
        original = span(item)
        if original and any(other and original.span.start < other.span.end
                            and other.span.start < original.span.end for other in reviewed_spans):
            continue
        kept.append(item)
    return kept + reviewed


class DocumentReconciler:
    def __init__(self, llm, requirement_extractor, deadline_extractor, batch_size=8):
        self.llm = llm
        self.requirements = requirement_extractor
        self.deadlines = deadline_extractor
        self.batch_size = batch_size

    def review_deadlines(self, document, deadlines):
        """Review event semantics independently of copied dates and first-pass labels."""
        source = source_chunk(document)
        output = [item.model_copy(deep=True) for item in deadlines]
        for start in range(0, len(output), self.batch_size):
            indices = list(range(start, min(start + self.batch_size, len(output))))
            def context(requested):
                return ("Classify the event governed by each timing rule from its source evidence. "
                        "submission means receipt of bids only; bid_validity means offers remain binding. "
                        "Contract deliverables are delivery/milestone/reporting; operational response limits "
                        "are service_level. Evidence age/validity constraints are other. Never classify by "
                        "the verb submit alone. Do not change dates, offsets or source evidence.\n"
                        + json.dumps([{"index": i, "expression": output[i].raw_temporal_expression,
                                       "source": output[i].source_quote} for i in requested], ensure_ascii=False))
            result = self._review(system="Review temporal event semantics from source only.",
                prompt="", prompt_factory=context, schema=TemporalReview, strict_schema=True,
                indices=indices, source=source, reference_count=len(output))
            for decision in result.decisions:
                output[decision.index].deadline_type = decision.deadline_type
        return output

    def _review(self, *, system, prompt, schema, strict_schema, indices, source, reference_count, coverage_pages=None,
                prompt_factory=None):
        arguments = dict(system=system, prompt=prompt, schema=schema, strict_schema=strict_schema,
                         source=source, reference_count=reference_count)
        try:
            request = dict(arguments)
            if prompt_factory is not None:
                request["prompt"] = prompt_factory(indices)
            return self._review_once(**request, indices=indices, coverage_pages=coverage_pages)
        except (StructuredOutputError, RequestTooLargeError, ReviewValidationError) as exc:
            logger.warning("Review recovery: schema=%s indices=%s failure=%s action=%s",
                           schema.__name__, indices, type(exc).__name__,
                           "split" if len(indices) > 1 else "stop")
            # Reduce output complexity only after bounded output repair fails.
            # Never split/retry rate limits, budgets, authentication or network errors.
            if len(indices) <= 1:
                raise
            middle = len(indices) // 2
            left = self._review(**arguments, indices=indices[:middle], coverage_pages=coverage_pages,
                                prompt_factory=prompt_factory)
            right = self._review(**arguments, indices=indices[middle:],
                                 coverage_pages=set() if coverage_pages is not None else None,
                                 prompt_factory=prompt_factory)
            values = {"decisions": [*left.decisions, *right.decisions]}
            if coverage_pages is not None:
                values.update(additional_requirements=left.additional_requirements,
                              deadlines=left.deadlines)
            return schema.model_validate(values)

    def _review_once(self, *, system, prompt, schema, strict_schema, indices, source, reference_count, coverage_pages=None):
        # JSON schema validity does not establish source validity. Give the
        # model one bounded opportunity to repair missing references or quotes.
        decision_type = get_args(schema.model_fields["decisions"].annotation)[0]
        fields = {"decisions": (conlist(decision_type, min_length=len(indices), max_length=len(indices)), ...)}
        allowed_units = [i for i, block in enumerate(source.block_spans)
                         if coverage_pages is not None and block.page in coverage_pages]
        if coverage_pages is not None:
            for name in ("additional_requirements", "deadlines"):
                member_type = get_args(schema.model_fields[name].annotation)[0]
                if not allowed_units:
                    fields[name] = (conlist(member_type, max_length=0), ...)
                else:
                    # Constrain global source-unit identifiers to this audit's
                    # pages; the prompt also includes context audited earlier.
                    evidence_type = Literal[tuple(allowed_units)]
                    bounded_member = create_model(
                        f"{member_type.__name__}Evidence", __base__=member_type,
                        evidence_indices=(list[evidence_type], Field(min_length=1)),
                    )
                    fields[name] = (list[bounded_member], ...)
        bounded_schema = create_model(f"{schema.__name__}_{len(indices)}", __base__=schema, **fields)
        prompt = (f"Return exactly {len(indices)} decisions for indices {json.dumps(indices)}. "
                  "Coverage additions and deadlines never replace the requested decisions.\n" + prompt)
        if coverage_pages is not None:
            prompt += ("\nAllowed global SOURCE_UNITS indices for coverage evidence: "
                       + json.dumps(allowed_units)
                       + ". Do not renumber source units. Context on previously audited pages "
                       "is for classification only; return no coverage items if this list is empty.")
        prompt += ("\nFINAL RESPONSE SCOPE: return decisions only for " + json.dumps(indices)
                   + ". This subset overrides broader index lists in the context above. "
                   "Retain global indices; never renumber them.")
        for attempt in range(2):
            logger.info("Semantic review: schema=%s indices=%s attempt=%d/2 coverage_units=%d",
                        bounded_schema.__name__, indices, attempt + 1, len(allowed_units))
            result = self.llm.structured(system=system, prompt=prompt, schema=bounded_schema, strict_schema=strict_schema)
            try:
                _decisions(result.decisions, indices)
                if coverage_pages is not None:
                    for item in [*result.additional_requirements, *result.deadlines]:
                        selected_evidence(item.evidence_indices, source, coverage_pages)
                for decision in result.decisions:
                    # Resolve references to original source text before checking
                    # claims. Each evidence field is independent of the others.
                    if isinstance(decision, ArtifactResolution):
                        for unit_field, anchor_field in (
                            ("identity_units", "identity_anchor"), ("stage_units", "stage_anchor"),
                            ("alternative_units", "alternative_anchor"),
                        ):
                            units = getattr(decision, unit_field)
                            if units:
                                evidence = selected_evidence(units, source, set(source.pages))
                                setattr(decision, anchor_field, evidence.quote)
                        if decision.signature_units:
                            decision.signature_anchors = [selected_evidence([unit], source, set(source.pages)).quote
                                                          for unit in decision.signature_units]
                    target = getattr(decision, "canonical_index", decision.index)
                    if not 0 <= target < reference_count:
                        raise ValueError("Referenced identity index is outside the catalogue")
                    invalid = [name for name in ("identity_anchor", "stage_anchor", "alternative_anchor")
                               if getattr(decision, name, None) and ground(getattr(decision, name), source) is None]
                    bad_signatures = [quote for quote in getattr(decision, "signature_anchors", [])
                                      if ground(quote, source) is None]
                    if invalid or bad_signatures:
                        if not attempt:
                            raise ValueError(
                                f"Decision {decision.index} has non-source quotes in fields "
                                f"{invalid + (['signature_anchors'] if bad_signatures else [])}. "
                                "Copy a contiguous source substring exactly. If no quote supports the claim, "
                                "return null/empty evidence and retain unspecified timing, self identity, "
                                "and no unsupported signature or alternative claim."
                            )
                        # Optional review claims must never make fabricated evidence
                        # authoritative or discard otherwise grounded extraction.
                        # Keep the original artifact; unresolved timing stays reviewable.
                        logger.warning("Unverified artifact review evidence removed: index=%d fields=%s",
                                       decision.index, invalid + (['signature_anchors'] if bad_signatures else []))
                        decision._review_warning = (
                            "Review required: source evidence could not be verified for "
                            + ", ".join(invalid + (['signature_anchors'] if bad_signatures else [])) + "."
                        )
                        if "identity_anchor" in invalid:
                            decision.identity_anchor = None
                            decision.canonical_index = decision.index
                        if "stage_anchor" in invalid:
                            decision.stage_anchor = None
                            decision.delivery_stage = "unspecified"
                            decision.requirement_index = None
                        if "alternative_anchor" in invalid:
                            decision.alternative_anchor = None
                            decision.alternative_members = []
                            # Unverified alternatives cannot become independent
                            # mandatory submission blockers.
                            decision.stage_anchor = None
                            decision.delivery_stage = "unspecified"
                        if bad_signatures:
                            decision.signature_anchors = [quote for quote in decision.signature_anchors
                                                          if quote not in bad_signatures]
                return result
            except ValueError as exc:
                logger.warning("Semantic validation rejected: schema=%s indices=%s attempt=%d/2 error=%s",
                               bounded_schema.__name__, indices, attempt + 1, type(exc).__name__)
                if attempt:
                    raise ReviewValidationError(str(exc)) from exc
                prompt += ("\nRepair the complete response. Validation error: " + str(exc)
                           + "\nRequired indices: " + json.dumps(indices)
                           + "\nPrevious response:\n" + result.model_dump_json())

    def review_requirements(self, document, requirements):
        source = source_chunk(document)
        edges, extra, deadlines, reviewed_pages = [], [], [], set()
        work = []
        for start in range(0, len(requirements), self.batch_size):
            indices = list(range(start, min(start + self.batch_size, len(requirements))))
            pages = {s.page for i in indices for s in requirements[i].sources}
            work.append((indices, pages))
        covered = set().union(*(pages for _, pages in work)) if work else set()
        work.extend(([], {page}) for page in sorted({b.page for b in document.blocks} - covered))
        for indices, pages in work:
            coverage_pages = pages - reviewed_pages
            reviewed_pages.update(pages)
            # Do not show the first pass's labels to the independent reviewer:
            # otherwise a review tends to repeat the very labels it must check.
            peers = {i: {"id": r.requirement_id, "text": r.description,
                         "evidence": [s.quote for s in r.sources]}
                     for i, r in enumerate(requirements)
                     if any(s.page in pages for s in r.sources)}
            review = self._review(
                indices=indices, source=source, reference_count=len(requirements), coverage_pages=coverage_pages,
                system="Review procurement semantics using source evidence. Return the requested schema.",
                prompt=(
                    "Review exactly these requirement indices: " + json.dumps(indices)
                    + ". Classify each independently by what it requires, not its section heading or neighbours. "
                    "scope distinguishes bid preparation/submission, bidder eligibility, solution properties, "
                    "and performance of the awarded contract. If ambiguous use unspecified. "
                    "The known requirements already carry original source evidence. For an unnumbered table requirement, retain the row subject, "
                    "qualifications and alternatives in description. Never rewrite a numbered clause. "
                    "Set duplicate_of only for a semantic restatement of an existing peer; never merge distinct "
                    "explicit identifiers or complementary obligations. Prefer retaining the explicit identifier. "
                    "Return additional_requirements only for explicit obligations in SOURCE omitted from ALL peers, "
                    "including table rows, preserving their subject and alternatives; do not invent identifiers. "
                    "Headings, captions, bare artifact names and background descriptions are not obligations "
                    "on their own. A table obligation needs both its subject and its qualifying rule. "
                    "Also return every temporal obligation in SOURCE, including relative milestones, operational "
                    "time limits and durations. Copy full temporal expressions and their source sentences exactly; "
                    "do not calculate dates. Do not treat qualification experience as a deadline. "
                    "For explicit quantified relative periods populate offset_value, offset_unit and "
                    "offset_direction, including amounts spelled out as words. Converting an amount to "
                    "an integer is allowed; calculating an absolute due date is not. "
                    "deadline_type submission is exclusively receipt of bids/offers; implementation outcomes "
                    "are milestone or delivery; service response limits are service_level; required reporting "
                    "is reporting. Classify from the event, never from the verb submit alone. "
                    "Only propose additions and temporal rules on these newly audited pages: "
                    + json.dumps(sorted(p for p in coverage_pages if p is not None)) + ". "
                    "For every coverage addition or temporal rule choose evidence_indices from SOURCE_UNITS. "
                    "These are source unit indices, never requirement indices. Include the units establishing "
                    "both a table's subject and its rule. Evidence text is recovered by code, so leave "
                    "evidence_anchor/source_quote empty; do not invent citations. "
                    "Do not expand abbreviations or translate source text.\nPEERS:\n"
                    + json.dumps(peers, ensure_ascii=False) + "\nSOURCE_UNITS:\n"
                    + json.dumps([{"index": i, "page": b.page, "text": b.text} for i, b in enumerate(document.blocks)
                                  if b.page in pages], ensure_ascii=False)
                ), schema=RequirementReview, strict_schema=True,
            )
            decisions = _decisions(review.decisions, indices)
            for i, decision in decisions.items():
                item = requirements[i]
                item.scope, item.category = decision.scope, decision.category
                if not item.requirement_id and decision.description:
                    item.description = decision.description.strip()
                target = decision.duplicate_of
                if target is not None:
                    if target not in peers or target == i:
                        raise ValueError("Requirement review referenced an invalid duplicate")
                    owner = requirements[target]
                    if item.requirement_id and owner.requirement_id:
                        if normalize_identifier(item.requirement_id) != normalize_identifier(owner.requirement_id):
                            raise ValueError("Review attempted to merge distinct requirement identifiers")
                    edges.append((i, target))
            candidates = []
            for candidate in review.additional_requirements:
                evidence = selected_evidence(candidate.evidence_indices, source, coverage_pages)
                data = candidate.model_dump()
                data["evidence_anchor"] = evidence.quote
                candidates.append(RawRequirement.model_validate(data))
            extra.extend(self.requirements.normalize(RequirementExtraction(requirements=candidates), source,
                                                      recover_labelled=False))
            for raw in review.deadlines:
                evidence = selected_evidence(raw.evidence_indices, source, coverage_pages)
                data = raw.model_dump()
                data["source_quote"] = evidence.quote
                if ground(raw.raw_temporal_expression, source) is None:
                    data["raw_temporal_expression"] = evidence.quote
                deadline = self.deadlines._ground_and_normalize(RawTenderDeadline.model_validate(data), source)
                if deadline is None:
                    raise ValueError("Temporal review returned ungrounded evidence")
                deadlines.append(deadline)
        owners = identity_components(len(requirements), edges, [r.requirement_id for r in requirements])
        for i, owner in enumerate(owners):
            if owner != i:
                requirements[owner].sources = merge_sources(requirements[owner].sources, requirements[i].sources)
        return [r for i, r in enumerate(requirements) if owners[i] == i] + extra, deadlines

    def review_artifacts(self, document, artifacts, requirements):
        if not artifacts:
            return artifacts
        source = source_chunk(document)
        catalog = [{"index": i, "id": a.artifact_id, "name": a.name,
                    "type": a.artifact_type, "quotes": a.source_quotes}
                   for i, a in enumerate(artifacts)]
        resolved = {}
        for start in range(0, len(artifacts), self.batch_size):
            indices = list(range(start, min(start + self.batch_size, len(artifacts))))
            def artifact_context(requested):
                relevant_pages = {s.page for i in requested for s in artifacts[i].sources}
                for block in document.blocks:
                    if any(identifier_in_text(artifacts[i].artifact_id, block.text)
                           or (fold(artifacts[i].name) and fold(artifacts[i].name) in fold(block.text))
                           for i in requested):
                        relevant_pages.add(block.page)
                # Keep global identities available for links and alternatives,
                # but do not repeat every artifact's evidence and full requirement models.
                compact_catalog = [{"index": a["index"], "id": a["id"], "name": a["name"], "type": a["type"]}
                                   for a in catalog]
                compact_peers = {i: {"text": r.description, "scope": r.scope,
                                     "evidence": [s.quote for s in r.sources]}
                                 for i, r in enumerate(requirements)
                                 if any(s.page in relevant_pages for s in r.sources)}
                return ("\nCATALOG:\n" + json.dumps(compact_catalog, ensure_ascii=False)
                        + "\nPEERS:\n" + json.dumps(compact_peers, ensure_ascii=False)
                        + "\nSOURCE_UNITS:\n" + json.dumps([
                            {"index": index, "page": block.page, "text": block.text}
                            for index, block in enumerate(document.blocks) if block.page in relevant_pages
                        ], ensure_ascii=False)
                        + "\nSOURCE:\n" + page_context(document, relevant_pages))

            instructions = (
                    "Resolve the artifact indices in FINAL RESPONSE SCOPE. canonical_index identifies the same real-world deliverable in CATALOG, not a similar "
                    "deliverable. Different explicit identifiers are different artifacts. Use identity_anchor to "
                    "quote the source establishing shared identity when names differ or a heading supplies an id. "
                    "An id-less reference can resolve to a named template. Identity must not change timing. "
                    "delivery_stage must follow the obligation's lifecycle, supported by stage_anchor. "
                    "When SOURCE does not establish submission timing, use unspecified, never assume bid submission. "
                    "Use requirement_index only for the PEER obligation that actually demands this deliverable. "
                    "Preserve conditional applicability in condition and requirement_type. "
                    "signature_anchors must quote explicit signing instructions for this artifact, including "
                    "instructions elsewhere in SOURCE. No signing instruction means an empty list. "
                    "If one obligation permits alternative deliverables, list ALL alternative artifact indices "
                    "in alternative_members and quote that whole obligation in alternative_anchor. These are "
                    "one-of choices, not separate mandatory uploads. Otherwise return empty alternatives. "
                    "Return one decision per requested index; no source-specific assumptions."
                    " For evidence select global SOURCE_UNITS indices in identity_units, stage_units, "
                    "signature_units and alternative_units. Leave copied anchors null/empty when using units. "
                    "A selected unit must support that particular field, not merely mention the artifact. "
                    "Identity, timing, conditionality and signing are independent: failure to link an identity "
                    "must not erase known timing or signing. Inspect table headings and row columns together. "
                    "For aliases choose the catalogue's canonical identity, supported by identity_units. "
                    "Select signature_units even if the instruction appears elsewhere than the form list. "
                    "Populate fields_required with exact source labels of required template input fields; "
                    "never infer field labels from a form name. Preserve source language in conditions. "
                    "requirement_index is optional; use null rather than an unrelated parent."
                )
            result = self._review(
                prompt_factory=lambda requested: instructions + artifact_context(requested),
                indices=indices, source=source, reference_count=len(artifacts),
                system="Resolve document artifacts and their logical relationships from quoted evidence.",
                prompt=instructions, schema=ArtifactReview, strict_schema=True,
            )
            resolved.update(_decisions(result.decisions, indices))

        output = [a.model_copy(deep=True) for a in artifacts]
        # Recover identity from an actual source heading using identifiers
        # already established by the document, without an identifier pattern
        # or a dictionary of form names.
        known_ids = {normalize_identifier(a.artifact_id): a.artifact_id for a in artifacts if a.artifact_id}
        for item in output:
            if not item.artifact_id and ground(item.name, source):
                candidates = [value for value in known_ids.values() if identifier_in_text(value, item.name)]
                if len(candidates) == 1:
                    item.artifact_id = candidates[0]
        alternative_warnings = set()
        for i, decision in resolved.items():
            item = output[i]
            item.review_note = decision._review_warning
            item.fields_required = list(dict.fromkeys(
                match.text for field in decision.fields_required if (match := ground(field, source)) is not None
            ))
            if not 0 <= decision.canonical_index < len(artifacts):
                raise ValueError("Artifact review referenced an invalid identity")
            owner = artifacts[decision.canonical_index]
            different_ids = item.artifact_id and owner.artifact_id and (
                normalize_identifier(item.artifact_id) != normalize_identifier(owner.artifact_id))
            if different_ids:
                raise ValueError("Artifact review attempted to merge different identifiers")
            identity = ground(decision.identity_anchor, source)
            if decision.canonical_index != i:
                if fold(item.name) != fold(owner.name) and identity is None:
                    raise ValueError("Artifact identity link lacks source evidence")
                if owner.artifact_id and not item.artifact_id:
                    if identity is None or not identifier_in_text(owner.artifact_id, identity.text):
                        raise ValueError("Artifact identifier link lacks quoted identity")
                item.artifact_id, item.name, item.artifact_type = owner.artifact_id, owner.name, owner.artifact_type
                if identity:
                    item.decision_sources = merge_sources(item.decision_sources, [identity.source])
            stage = ground(decision.stage_anchor, source)
            item.delivery_stage = decision.delivery_stage if stage else "unspecified"
            item.requirement_type, item.condition = decision.requirement_type, decision.condition
            if decision.requirement_index is not None:
                parent = (requirements[decision.requirement_index]
                          if 0 <= decision.requirement_index < len(requirements) else None)
                parent_quotes = [ground(s.quote, source) for s in parent.sources] if parent else []
                related = bool(stage and any(quote and (quote.span.contains(stage.span)
                                                      or stage.span.contains(quote.span))
                                             for quote in parent_quotes))
                conflict = bool(parent and parent.scope == "contract_delivery"
                                and item.delivery_stage in {"bid_submission", "conditional_bid_submission"})
                own_quotes = [ground(s.quote, source) for s in item.sources]
                independently_supported = bool(stage and any(
                    quote and (quote.span.contains(stage.span) or stage.span.contains(quote.span))
                    for quote in own_quotes))
                if not related and independently_supported:
                    logger.warning("Artifact parent link discarded: index=%d requirement_index=%d "
                                   "action=retain_independently_grounded_timing", i, decision.requirement_index)
                    # The optional parent association was wrong; the artifact's
                    # own timing evidence is still valid and must survive.
                    related, conflict = True, False
                if not related or conflict:
                    logger.warning("Artifact timing rejected: index=%d requirement_index=%d valid_reference=%s "
                                   "related_evidence=%s lifecycle_conflict=%s action=review_required",
                                   i, decision.requirement_index, parent is not None, related, conflict)
                    item.review_note = (item.review_note + " Review required: artifact timing could not be "
                                        "verified against the linked requirement.").strip()
                    item.delivery_stage = "unspecified"
                    # Do not attach unrelated source evidence as verified timing.
                    stage = None
            if stage:
                item.decision_sources = merge_sources(item.decision_sources, [stage.source])
            for quote in decision.signature_anchors:
                signature = ground(quote, source)
                if signature is None or not (identifier_in_text(item.artifact_id, signature.text)
                                              or fold(item.name) in fold(signature.text)):
                    raise ValueError("Signature instruction lacks grounded artifact identity")
                item.signature_sources = merge_sources(item.signature_sources, [signature.source])
            item.signature_required = bool(item.signature_sources)
            if decision.alternative_members:
                members = set(decision.alternative_members) | {i}
                choice = ground(decision.alternative_anchor, source)
                valid_members = members <= set(range(len(artifacts))) and len(members) >= 2
                named_members = bool(valid_members and choice and all(
                    identifier_in_text(artifacts[member].artifact_id, choice.text)
                    or (fold(artifacts[member].name) and fold(artifacts[member].name) in fold(choice.text))
                    for member in members))
                if not named_members:
                    logger.warning("Artifact alternative rejected: index=%d members=%s valid_references=%s "
                                   "grounded_quote=%s all_members_named=%s action=review_required",
                                   i, sorted(members), valid_members, choice is not None, named_members)
                    # Preserve grounded extraction without inventing a one-of
                    # relationship or turning uncertain alternatives into blockers.
                    # Apply final review flags after all decisions, so later rows
                    # cannot overwrite them with a claimed submission stage.
                    for member in members & set(range(len(artifacts))):
                        alternative_warnings.add(member)
                    continue
                key = hashlib.sha256((document.filename + fold(choice.text)).encode()).hexdigest()[:20]
                for member in members:
                    output[member].alternative_group = key
                    output[member].alternative_quote = choice.text
        for member in alternative_warnings:
            output[member].delivery_stage = "unspecified"
            output[member].review_note = (output[member].review_note +
                " Review required: proposed alternative deliverables were not all established by source evidence.").strip()
        identity_edges = [(i, d.canonical_index) for i, d in resolved.items()]
        first_by_id = {}
        for i, item in enumerate(output):
            key = normalize_identifier(item.artifact_id)
            if key:
                if key in first_by_id:
                    identity_edges.append((i, first_by_id[key]))
                else:
                    first_by_id[key] = i
        owners = identity_components(len(output), identity_edges, [a.artifact_id for a in output])
        resolved_ids = [a.artifact_id for a in output]
        for i, owner in enumerate(owners):
            output[i].artifact_id = resolved_ids[owner]
            output[i].name = artifacts[owner].name
            output[i].artifact_type = artifacts[owner].artifact_type
        return output
