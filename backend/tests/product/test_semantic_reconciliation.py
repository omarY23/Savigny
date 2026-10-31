"""Synthetic documents exercise relationships without sample-tender lookups."""
import pytest

from app.documents.models import ParsedDocument, DocumentBlock
from app.documents.chunking.pages import PageContextChunker
from app.product.contract import build_extraction_payload
from app.product.deduplication.artifacts import ArtifactDeduplicator
from app.product.extraction.requirements import RequirementExtractor
from app.product.extraction.deadlines import DeadlineExtractor
from app.product.grounding import ground
from app.product.models.artifacts import RequiredArtifact
from app.product.models.compliance import TenderAnalysis
from app.product.models.deadlines import RawTenderDeadline
from app.product.models.requirements import Requirement, RawRequirement
from app.product.reconciliation import (
    DocumentReconciler, RequirementReview, RequirementDecision,
    ArtifactReview, ArtifactResolution, identity_components, source_chunk,
    reconcile_deadlines,
    CoverageRequirement, CoverageDeadline,
)
from tests.fakes import FakeLLM


CHOICE = "Submit Financial evidence or Assurance summary with the offer."
SIGN = "An authorised representative must sign TZ-992."
DELIVERY = "After contract award, provide Acceptance record."
MILESTONE = "Launch service no later than seven weeks after contract signature."
IDENTITY = "TZ-992 Supplier declaration"
DOCUMENT = ParsedDocument(id="synthetic", filename="unrelated.pdf", page_count=2, blocks=[
    DocumentBlock(id="one", page=1, text="Offer attachments\n" + IDENTITY + "\n" + CHOICE),
    DocumentBlock(id="two", page=2, text=SIGN + "\n" + DELIVERY + "\n" + MILESTONE
                  + "\nQuality assurance | accredited certificate or documented processes"),
])


def artifact(name, quote, **fields):
    source = ground(quote, source_chunk(DOCUMENT)).source
    return RequiredArtifact(name=name, artifact_type=fields.pop("artifact_type", "evidence"),
                            delivery_stage="bid_submission", requirement_type="required",
                            source_quotes=[quote], sources=[source], page=source.page, **fields)


def artifacts():
    return [artifact("Financial evidence", CHOICE), artifact("Assurance summary", CHOICE),
            artifact("Supplier declaration", IDENTITY, artifact_id="TZ-992", artifact_type="form"),
            artifact("TZ-992 Supplier declaration", IDENTITY, artifact_type="form"),
            artifact("Acceptance record", DELIVERY)]


def decision(index, **fields):
    return ArtifactResolution(index=index, canonical_index=fields.pop("canonical_index", index),
                              delivery_stage=fields.pop("delivery_stage", "bid_submission"),
                              stage_anchor=fields.pop("stage_anchor", CHOICE),
                              requirement_type="required", **fields)


def artifact_review():
    return ArtifactReview(decisions=[
        decision(0, alternative_members=[0, 1], alternative_anchor=CHOICE),
        decision(1, alternative_members=[0, 1], alternative_anchor=CHOICE),
        decision(2, stage_anchor=IDENTITY, signature_anchors=[SIGN]),
        decision(3, canonical_index=2, identity_anchor=IDENTITY, stage_anchor=IDENTITY, signature_anchors=[SIGN]),
        decision(4, delivery_stage="post_award", stage_anchor=DELIVERY),
    ])


def reconciler(response):
    llm = FakeLLM(response)
    return DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))


def test_choice_is_one_obligation_and_cross_page_signature_and_identity_are_preserved():
    result = reconciler(artifact_review()).review_artifacts(DOCUMENT, artifacts(), [])
    result = ArtifactDeduplicator().deduplicate(result)
    assert len(result) == 4  # Two evidence alternatives, one form, one post-award record.
    payload = build_extraction_payload(TenderAnalysis(artifacts=result))
    [row] = payload["required_documents"]
    assert row["alternatives"] == ["Financial evidence", "Assurance summary"]
    assert row["mandatory"] is True
    [form] = payload["forms"]
    assert form["form_id"] == "TZ-992"
    assert form["signature_required"] is True
    assert form["signature_sources"][0]["page"] == 2
    assert all("Acceptance" not in item["name"] for item in payload["required_documents"])


def test_unknown_stage_is_reviewed_instead_of_assumed_to_be_bid_submission():
    review = ArtifactReview(decisions=[decision(0, stage_anchor=None)])
    [result] = reconciler(review).review_artifacts(DOCUMENT, artifacts()[:1], [])
    assert result.delivery_stage == "unspecified"
    [row] = build_extraction_payload(TenderAnalysis(artifacts=[result]))["required_documents"]
    assert row["mandatory"] is False
    assert row["status"] == "REVIEW"


@pytest.mark.parametrize("mutation", ["signature", "identity", "alternatives", "missing", "duplicate"])
def test_invalid_semantic_links_are_rejected(mutation):
    review = artifact_review()
    if mutation == "signature":
        review.decisions[2].signature_anchors = ["Invented signing instruction"]
    elif mutation == "identity":
        review.decisions[3].identity_anchor = "Not in the document"
    elif mutation == "alternatives":
        review.decisions[0].alternative_members = [0, 4]
    elif mutation == "missing":
        review.decisions.pop()
    else:
        review.decisions.append(review.decisions[0])
    if mutation == "alternatives":
        result = reconciler(review).review_artifacts(DOCUMENT, artifacts(), [])
        assert result[0].delivery_stage == "unspecified"
        assert result[4].delivery_stage == "unspecified"
        assert "alternative deliverables" in result[4].review_note
        assert result[4].alternative_group is None
        return
    if mutation in {"signature", "identity"}:
        result = reconciler(review).review_artifacts(DOCUMENT, artifacts(), [])
        item = result[2 if mutation == "signature" else 3]
        assert item.delivery_stage == "bid_submission"  # independent valid stage survives
        assert item.review_note
        if mutation == "signature":
            assert item.signature_required is False
            assert item.signature_sources == []
        return
    with pytest.raises(ValueError):
        reconciler(review).review_artifacts(DOCUMENT, artifacts(), [])


def test_cycles_do_not_remove_all_duplicates_and_explicit_identifiers_win():
    assert identity_components(3, [(0, 1), (1, 0), (1, 2)], [None, None, "Different-789"]) == [2, 2, 2]
    with pytest.raises(ValueError):
        identity_components(3, [(0, 1), (1, 2)], ["First-12", None, "Second-54"])


def test_requirement_review_recovers_table_obligations_and_relative_milestones():
    source = ground(MILESTONE, source_chunk(DOCUMENT)).source
    requirement = Requirement(title="Launch", description=MILESTONE, requirement_type="required",
                              category="other", scope="bid_submission", sources=[source.model_dump()])
    review = RequirementReview(decisions=[RequirementDecision(
        index=0, scope="contract_delivery", category="delivery", evidence_anchor=MILESTONE)],
        additional_requirements=[CoverageRequirement(evidence_indices=[1],
            title="Quality assurance", description="Accredited certificate or documented processes",
            requirement_type="required", category="experience", scope="eligibility",
            evidence_anchor="Quality assurance | accredited certificate or documented processes")],
        deadlines=[CoverageDeadline(evidence_indices=[1],
            title="Launch", deadline_type="milestone", temporal_kind="relative",
            raw_temporal_expression="seven weeks after contract signature", source_quote=MILESTONE,
            relative_to="contract signature", offset_value=7, offset_unit="weeks", offset_direction="after")])
    requirements, deadlines = reconciler([review, RequirementReview()]).review_requirements(DOCUMENT, [requirement])
    assert requirements[0].scope == "contract_delivery"
    assert len(requirements) == 2
    [deadline] = deadlines
    assert deadline.offset_value == 7
    assert deadline.offset_unit == "weeks"
    assert deadline.relative_to == "contract signature"
    [exported] = build_extraction_payload(TenderAnalysis(deadlines=deadlines))["deadlines"]
    assert exported["due_at"] is None
    assert exported["relative_to"] == "contract signature"


def test_page_context_keeps_flat_table_identity_and_instructions_together():
    [one, two] = PageContextChunker().chunk(DOCUMENT)
    assert "TZ-992" in one.text and CHOICE in one.text
    assert two.block_spans[0].page == 2


def test_api_uses_page_context_for_tenders_and_smaller_chunks_for_bid_retrieval():
    from app.api.routes.dependencies import get_tender_analyzer, get_structural_chunker
    assert isinstance(get_tender_analyzer().chunker, PageContextChunker)
    assert not isinstance(get_structural_chunker(), PageContextChunker)


def test_review_audits_pages_even_when_the_first_pass_found_no_requirements():
    source_document = DOCUMENT.model_copy(update={"blocks": DOCUMENT.blocks[1:]})
    review = RequirementReview(additional_requirements=[CoverageRequirement(evidence_indices=[0],
        title="Quality assurance", description="Accredited certificate or documented processes",
        requirement_type="required", category="experience", scope="eligibility",
        evidence_anchor="Quality assurance | accredited certificate or documented processes")])
    requirements, _ = reconciler(review).review_requirements(source_document, [])
    assert len(requirements) == 1
    assert "accredited certificate" in requirements[0].description.lower()


def test_review_replaces_wrong_classification_of_the_same_deadline_expression():
    extractor = DeadlineExtractor(FakeLLM(None))
    raw = RawTenderDeadline(title="Launch", deadline_type="submission", temporal_kind="relative",
                            raw_temporal_expression="seven weeks after contract signature", source_quote=MILESTONE,
                            relative_to="contract signature", offset_value=7, offset_unit="weeks", offset_direction="after")
    initial = extractor._ground_and_normalize(raw, source_chunk(DOCUMENT))
    corrected = initial.model_copy(update={"deadline_type": "milestone"})
    [result] = reconcile_deadlines([initial], [corrected], DOCUMENT)
    assert result.deadline_type == "milestone"


def test_missing_review_references_can_be_repaired_with_validation_feedback():
    wrong = ArtifactReview()
    right = ArtifactReview(decisions=[decision(0)])
    reviewer = reconciler([wrong, right])
    reviewer.review_artifacts(DOCUMENT, artifacts()[:1], [])
    assert "Validation error" in reviewer.llm.calls[-1]["prompt"]


def main():
    """Optional live smoke test: python -m tests.product.test_semantic_reconciliation."""
    from app.api.routes.dependencies import get_llm_router
    from app.llm.policy import DataSensitivity
    llm = get_llm_router().strong(sensitivity=DataSensitivity.PUBLIC, allow_external=True)
    reviewer = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))
    result = reviewer.review_artifacts(DOCUMENT, artifacts(), [])
    payload = build_extraction_payload(TenderAnalysis(artifacts=ArtifactDeduplicator().deduplicate(result)))
    print("Choice groups:", [r["alternatives"] for r in payload["required_documents"] if r["alternatives"]])
    print("Forms:", [(r["form_id"], r["signature_required"]) for r in payload["forms"]])
    print("Stages:", [(a.name, a.delivery_stage) for a in result])
    assert any(len(row["alternatives"]) == 2 for row in payload["required_documents"])
    assert len(payload["forms"]) == 1 and payload["forms"][0]["signature_required"]
    assert not any("Acceptance" in r["name"] for r in payload["required_documents"])
    source = ground(MILESTONE, source_chunk(DOCUMENT)).source
    seed = Requirement(title="Launch", description=MILESTONE, requirement_type="required",
                       category="other", scope="bid_submission", sources=[source.model_dump()])
    checked, temporal = reviewer.review_requirements(DOCUMENT, [seed])
    print("Reviewed launch scope:", checked[0].scope)
    print("Recovered temporal offsets:", [(d.offset_value, d.offset_unit, d.relative_to) for d in temporal])
    assert checked[0].scope == "contract_delivery"
    assert any(d.offset_value == 7 and d.offset_unit == "weeks" for d in temporal)


if __name__ == "__main__":
    main()


@pytest.mark.parametrize("bad_index", [0, 99])
def test_coverage_evidence_is_repaired_inside_review(bad_index):
    candidate = CoverageRequirement(evidence_indices=[bad_index], title="Quality assurance",
        description="Accredited certificate or documented processes", requirement_type="required",
        category="experience", scope="eligibility")
    wrong = RequirementReview(additional_requirements=[candidate])
    right = RequirementReview(additional_requirements=[candidate.model_copy(update={"evidence_indices": [1]})])
    reviewer = reconciler([wrong, right])
    result = reviewer._review(system="test", prompt="test", schema=RequirementReview,
        strict_schema=True, indices=[], source=source_chunk(DOCUMENT), reference_count=0,
        coverage_pages={2})
    assert result.additional_requirements[0].evidence_indices == [1]
    assert "Validation error" in reviewer.llm.calls[-1]["prompt"]
    schema = reviewer.llm.calls[0]["schema"]
    with pytest.raises(ValueError):
        schema.model_validate(wrong.model_dump())
    assert schema.model_validate(right.model_dump()).additional_requirements[0].evidence_indices == [1]


def test_persistently_invalid_coverage_is_not_silently_accepted():
    wrong = RequirementReview(additional_requirements=[CoverageRequirement(evidence_indices=[0],
        title="Quality assurance", description="Accredited certificate", requirement_type="required",
        category="experience", scope="eligibility")])
    reviewer = reconciler(wrong)
    with pytest.raises(ValueError, match="outside the reviewed pages"):
        reviewer._review(system="test", prompt="test", schema=RequirementReview,
            strict_schema=True, indices=[], source=source_chunk(DOCUMENT), reference_count=0,
            coverage_pages={2})
    assert len(reviewer.llm.calls) == 2


def test_review_splits_failed_output_batches_and_preserves_all_decisions():
    from app.llm.providers.api import StructuredOutputError
    class Reviewer(FakeLLM):
        def structured(self, **kwargs):
            self.calls.append(kwargs)
            size = kwargs["schema"].model_json_schema()["properties"]["decisions"]["minItems"]
            if size > 1:
                raise StructuredOutputError("synthetic schema rejection")
            index = 0 if len(self.calls) == 2 else 1
            return RequirementReview(decisions=[RequirementDecision(index=index,
                scope="eligibility", category="experience")])
    llm = Reviewer(None)
    reviewer = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))
    result = reviewer._review(system="test", prompt="synthetic", schema=RequirementReview,
        strict_schema=True, indices=[0, 1], source=source_chunk(DOCUMENT), reference_count=2,
        coverage_pages={1, 2})
    assert [d.index for d in result.decisions] == [0, 1]
    assert len(llm.calls) == 3


def test_review_does_not_split_rate_limit_failures():
    from app.llm.providers.api import ProviderRateLimitError
    class Reviewer(FakeLLM):
        def structured(self, **kwargs):
            self.calls.append(kwargs)
            raise ProviderRateLimitError("synthetic quota")
    llm = Reviewer(None)
    reviewer = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))
    with pytest.raises(ProviderRateLimitError):
        reviewer._review(system="test", prompt="synthetic", schema=RequirementReview,
            strict_schema=True, indices=[0, 1], source=source_chunk(DOCUMENT), reference_count=2,
            coverage_pages={1, 2})
    assert len(llm.calls) == 1


def test_oversized_artifact_review_rebuilds_context_for_each_subset():
    from app.llm.providers.api import RequestTooLargeError
    class Reviewer(FakeLLM):
        def structured(self, **kwargs):
            self.calls.append(kwargs)
            size = kwargs["schema"].model_json_schema()["properties"]["decisions"]["minItems"]
            if size > 1:
                raise RequestTooLargeError("synthetic HTTP 413")
            if len(self.calls) == 2:
                return ArtifactReview(decisions=[decision(0)])
            return ArtifactReview(decisions=[decision(1, delivery_stage="post_award", stage_anchor=DELIVERY)])
    llm = Reviewer(None)
    reviewer = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))
    result = reviewer.review_artifacts(DOCUMENT, [artifacts()[0], artifacts()[4]], [])
    assert len(result) == 2
    assert len(llm.calls) == 3
    source_texts = [call["prompt"].split("SOURCE:\n", 1)[1] for call in llm.calls]
    assert CHOICE in source_texts[0] and DELIVERY in source_texts[0]
    assert CHOICE in source_texts[1] and DELIVERY not in source_texts[1]
    assert DELIVERY in source_texts[2] and CHOICE not in source_texts[2]
    assert all(len(text) < len(source_texts[0]) for text in source_texts[1:])


def test_single_item_oversized_review_stops_without_recursion():
    from app.llm.providers.api import RequestTooLargeError
    class Reviewer(FakeLLM):
        def structured(self, **kwargs):
            self.calls.append(kwargs)
            raise RequestTooLargeError("synthetic HTTP 413")
    llm = Reviewer(None)
    reviewer = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm))
    with pytest.raises(RequestTooLargeError):
        reviewer.review_artifacts(DOCUMENT, artifacts()[:1], [])
    assert len(llm.calls) == 1


def test_unverified_stage_is_exported_for_review_without_invented_quote():
    review = ArtifactReview(decisions=[decision(0, stage_anchor="A sentence absent from the source")])
    [item] = reconciler(review).review_artifacts(DOCUMENT, artifacts()[:1], [])
    assert item.delivery_stage == "unspecified"
    assert item.decision_sources == []
    [row] = build_extraction_payload(TenderAnalysis(artifacts=[item]))["required_documents"]
    assert row["status"] == "REVIEW"
    assert row["mandatory"] is False
    assert "stage_anchor" in row["note"]


def test_bad_quote_can_be_repaired_without_downgrading_valid_evidence():
    wrong = ArtifactReview(decisions=[decision(0, stage_anchor="Not in source")])
    right = ArtifactReview(decisions=[decision(0)])
    reviewer = reconciler([wrong, right])
    [item] = reviewer.review_artifacts(DOCUMENT, artifacts()[:1], [])
    assert item.delivery_stage == "bid_submission"
    assert item.review_note == ""
    assert "stage_anchor" in reviewer.llm.calls[-1]["prompt"]


@pytest.mark.parametrize("parent_kind", ["unrelated", "out_of_range", "conflicting", "related"])
def test_timing_relationship_is_validated_without_aborting_grounded_artifacts(parent_kind, caplog):
    quote = CHOICE if parent_kind in {"related", "conflicting"} else DELIVERY
    parent = Requirement(title="Synthetic obligation", description=quote, requirement_type="required",
        category="other", scope="contract_delivery" if parent_kind == "conflicting" else "bid_submission",
        sources=[ground(quote, source_chunk(DOCUMENT)).source.model_dump()])
    review = ArtifactReview(decisions=[decision(0, requirement_index=7 if parent_kind == "out_of_range" else 0)])
    [item] = reconciler(review).review_artifacts(DOCUMENT, artifacts()[:1], [parent])
    if parent_kind in {"related", "unrelated", "out_of_range"}:
        assert item.delivery_stage == "bid_submission"
        assert item.decision_sources
        assert not item.review_note
    else:
        assert item.delivery_stage == "unspecified"
        assert item.decision_sources == []
        assert "linked requirement" in item.review_note
        [row] = build_extraction_payload(TenderAnalysis(artifacts=[item]))["required_documents"]
        assert row["status"] == "REVIEW" and row["mandatory"] is False
        assert "Artifact timing rejected" in caplog.text
        assert CHOICE not in caplog.text and DELIVERY not in caplog.text


@pytest.mark.parametrize("members,anchor", [([0, 99], CHOICE), ([0], CHOICE), ([0, 1], None), ([0, 1], DELIVERY)])
def test_invalid_alternative_claims_preserve_artifacts_for_review(members, anchor, caplog):
    review = ArtifactReview(decisions=[
        decision(0, alternative_members=members, alternative_anchor=anchor), decision(1)])
    result = reconciler(review).review_artifacts(DOCUMENT, artifacts()[:2], [])
    assert len(result) == 2
    assert result[0].delivery_stage == "unspecified"
    assert result[0].review_note
    assert all(not item.alternative_group for item in result)
    assert "Artifact alternative rejected" in caplog.text
    assert CHOICE not in caplog.text and DELIVERY not in caplog.text
    payload = build_extraction_payload(TenderAnalysis(artifacts=result))
    assert len(payload["required_documents"]) == 2
    assert payload["required_documents"][0]["mandatory"] is False
