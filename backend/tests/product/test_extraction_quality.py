from pathlib import Path

from app.documents.chunking.structural import StructuralChunker
from app.documents.parsers.pymupdf_parser import PyMuPDFParser
from app.product.contract import build_extraction_payload, deadline_to_contract
from app.product.deduplication.requirements import RequirementDeduplicator
from app.product.extraction.requirements import RequirementExtractor
from app.product.models.artifacts import RawArtifact, RequiredArtifact
from app.product.models.compliance import TenderAnalysis
from app.product.models.deadlines import TenderDeadline
from app.product.models.requirements import RawRequirement, RequirementExtraction
from app.product.normalization.artifacts import normalize_artifact
from tests.fakes import FakeLLM, make_chunk


def test_sample_keeps_all_170_explicit_clauses_even_if_model_omits_them():
    document = PyMuPDFParser().parse(Path(__file__).parents[2] / "data/sample_tender.pdf")
    extractor = RequirementExtractor(FakeLLM(RequirementExtraction()))
    requirements = RequirementDeduplicator().deduplicate([
        requirement for chunk in StructuralChunker().chunk(document)
        for requirement in extractor.extract(chunk)
    ])
    assert {item.requirement_id for item in requirements} == {f"R{i:03}" for i in range(1, 171)}
    indexed = {item.requirement_id: item for item in requirements}
    assert "zwoelf Monaten" in indexed["R048"].description
    assert "verschluesselt" in indexed["R061"].description
    assert indexed["R163"].sources[0].page == 25
    assert indexed["R012"].requirement_type == "optional"


def test_source_wording_survives_corrupt_model_quote_and_translation():
    chunk = make_chunk([(24, "R158 - MUSS: Fuer den Zugriff ist Zustimmung erforderlich.")])
    raw = RawRequirement(
        requirement_id="R158", title="Zustimmung", description="Wrong translation",
        requirement_type="optional", category="legal", scope="contract_delivery",
        evidence_anchor="F�r den Zugriff ist Zustimmung erforderlich.",
    )
    [item] = RequirementExtractor(FakeLLM(RequirementExtraction(requirements=[raw]))).extract(chunk)
    assert item.description == "Fuer den Zugriff ist Zustimmung erforderlich."
    assert item.requirement_type == "required"
    assert item.scope == "contract_delivery"
    assert build_extraction_payload(TenderAnalysis(requirements=[item]))["requirements"][0]["scope"] == "contract_delivery"


def test_headings_and_appendix_references_are_not_recovered_as_requirements():
    chunk = make_chunk([(1, "R001 Overview\nA10 - Example API specification\nProject background.")])
    assert RequirementExtractor(FakeLLM(RequirementExtraction())).extract(chunk) == []


def test_bid_checklist_excludes_contract_deliverables_and_ids_do_not_make_forms():
    def artifact(**overrides):
        return RequiredArtifact(**{
            "name": "Document", "artifact_type": "report", "delivery_stage": "bid_submission",
            "requirement_type": "required", **overrides,
        })
    payload = build_extraction_payload(TenderAnalysis(artifacts=[
        artifact(name="Monthly report", delivery_stage="post_award"),
        artifact(name="Report on request", delivery_stage="on_request"),
        artifact(name="Reference report", artifact_id="A10"),
        artifact(name="Bid form", artifact_type="form", artifact_id="F01"),
    ]))
    assert [item["name"] for item in payload["required_documents"]] == ["Reference report"]
    assert [item["name"] for item in payload["forms"]] == ["Bid form"]
    assert payload["forms"][0]["signature_required"] is False


def test_signature_requires_an_exact_quote_in_the_artifact_evidence():
    chunk = make_chunk([(1, "Das Formblatt F01 ist unterschrieben einzureichen.")])
    raw = RawArtifact(
        artifact_id="F01", name="Formblatt", artifact_type="form",
        delivery_stage="bid_submission", requirement_type="required",
        evidence_anchor=chunk.text,
    )
    assert normalize_artifact(raw, chunk=chunk).signature_required is False
    raw.signature_anchor = "unterschrieben einzureichen"
    signed = normalize_artifact(raw, chunk=chunk)
    assert signed.signature_required is True
    payload = build_extraction_payload(TenderAnalysis(artifacts=[signed]))
    assert payload["forms"][0]["signature_required"] is True
    raw.signature_anchor = "Invented signature requirement"
    assert normalize_artifact(raw, chunk=chunk).signature_required is False


def test_date_only_deadlines_preserve_time_precision():
    deadline = TenderDeadline(title="Publication", deadline_type="publication",
                              temporal_kind="absolute", raw_temporal_expression="01.09.2026",
                              source_quote="Publication 01.09.2026")
    assert deadline_to_contract(deadline)["has_time"] is False
