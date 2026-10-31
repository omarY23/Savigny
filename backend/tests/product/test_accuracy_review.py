from datetime import datetime, timedelta

import pymupdf

from app.documents.parsers.pymupdf_parser import PyMuPDFParser
from app.product.contract import deadline_to_contract, build_extraction_payload
from app.product.extraction.deadlines import DeadlineExtractor
from app.product.extraction.requirements import RequirementExtractor
from app.product.grounding import ground
from app.product.models.compliance import TenderAnalysis
from app.product.models.deadlines import RawTenderDeadline
from app.product.normalization.deadlines import normalize_deadline
from app.product.normalization.temporal import TemporalParser
from app.product.reconciliation import (DocumentReconciler, ArtifactResolution, ArtifactReview,
    TemporalReview, TemporalDecision, source_chunk)
from tests.fakes import FakeLLM
from tests.product.test_semantic_reconciliation import DOCUMENT, artifacts, IDENTITY, SIGN


def test_source_unit_evidence_preserves_signature_independently_of_identity():
    review = ArtifactReview(decisions=[ArtifactResolution(index=0, canonical_index=0,
        delivery_stage="bid_submission", requirement_type="required", stage_units=[0],
        signature_units=[1], identity_anchor="Invented identity quote")])
    llm = FakeLLM(review)
    result = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm)).review_artifacts(
        DOCUMENT, [artifacts()[2]], [])
    [item] = result
    assert item.signature_required
    assert SIGN in item.signature_sources[0].quote
    assert item.delivery_stage == "bid_submission"
    assert item.artifact_id == "TZ-992"
    assert item.review_note


def test_fields_must_be_present_in_source_and_reach_form_contract():
    review = ArtifactReview(decisions=[ArtifactResolution(index=0, canonical_index=0,
        delivery_stage="bid_submission", requirement_type="required", stage_units=[0],
        fields_required=["Supplier declaration", "A nonexistent label"])])
    llm = FakeLLM(review)
    result = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm)).review_artifacts(
        DOCUMENT, [artifacts()[2]], [])
    [row] = build_extraction_payload(TenderAnalysis(artifacts=result))["forms"]
    assert row["fields_required"] == ["Supplier declaration"]


def test_temporal_semantic_review_changes_type_without_touching_expression():
    source = source_chunk(DOCUMENT)
    raw = RawTenderDeadline(title="Synthetic", source_quote="Launch service no later than seven weeks after contract signature.", deadline_type="submission", temporal_kind="relative",
        raw_temporal_expression="seven weeks after contract signature", offset_value=7,
        offset_unit="weeks", offset_direction="after", relative_to="contract signature")
    deadline = normalize_deadline(raw, expression=raw.raw_temporal_expression,
                                  source=ground(raw.raw_temporal_expression, source).source)
    llm = FakeLLM(TemporalReview(decisions=[TemporalDecision(index=0, deadline_type="milestone")]))
    [reviewed] = DocumentReconciler(llm, RequirementExtractor(llm), DeadlineExtractor(llm)).review_deadlines(
        DOCUMENT, [deadline])
    assert reviewed.deadline_type == "milestone"
    assert reviewed.raw_temporal_expression == deadline.raw_temporal_expression
    assert reviewed.sources == deadline.sources
    assert reviewed.offset_value == 7
    assert deadline.deadline_type == "submission"


def test_explicit_standard_and_daylight_zones_convert_to_utc_contract():
    for zone, offset in [("CET", 1), ("CEST", 2)]:
        expression = "14.07.2031, 12:00 " + zone
        from app.documents.models import DocumentChunk
        chunk = DocumentChunk(id="date", document_id="date", text=expression, pages=[1])
        raw = RawTenderDeadline(title="Cutoff", deadline_type="submission", temporal_kind="absolute",
                                raw_temporal_expression=expression, source_quote=expression)
        deadline = normalize_deadline(raw, expression=expression, source=ground(expression, chunk).source)
        assert deadline.date.utcoffset() == timedelta(hours=offset)
        assert deadline_to_contract(deadline)["due_at"] == f"2031-07-14T{12-offset:02d}:00:00"
    assert TemporalParser().scan("14.07.2031 12:00 CST").timezone.offset is None


def test_native_table_columns_and_adjacent_prose_survive(tmp_path):
    path = tmp_path / "unrelated.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((40, 40), "Complete the following templates.")
    for x in [40, 180, 320]: page.draw_line((x, 70), (x, 160))
    for y in [70, 100, 130, 160]: page.draw_line((40, y), (320, y))
    for x,y,text in [(50,90,"Template"),(190,90,"Required"),(50,120,"Q77"),
                     (190,120,"Yes"),(50,150,"Q88"),(190,150,"If applicable")]:
        page.insert_text((x,y),text)
    doc.save(path)
    doc.close()
    parsed = PyMuPDFParser().parse(path)
    tables = [b for b in parsed.blocks if b.block_type == "table"]
    assert len(tables) == 1
    assert "Q77 | Yes" in tables[0].text
    assert "Q88 | If applicable" in tables[0].text
    assert tables[0].metadata["rows"][0] == ["Template", "Required"]
    assert any("Complete the following templates" in b.text for b in parsed.blocks)
