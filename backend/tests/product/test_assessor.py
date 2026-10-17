# tests/product/test_assessor.py

from app.product.compliance.assessor import (
    Assessment,
    AssessmentBatch,
    BidAssessor,
    TenderRequirement,
)
from tests.fakes import FakeLLM, make_chunk

BID = make_chunk(
    [
        (3, "Wir verfuegen ueber ein gueltiges ISO-27001-Zertifikat fuer den Betriebsstandort."),
        (4, "Die Betriebshaftpflicht deckt 1 Mio. EUR je Schadensfall."),
    ],
    document_id="bid-1",
)

REQUIREMENTS = [
    TenderRequirement("R043", "Gueltiges ISO-27001-Zertifikat fuer den Betriebsstandort vorlegen."),
    TenderRequirement("R031", "Betriebshaftpflicht mit mindestens 3 Mio. EUR je Schadensfall."),
    TenderRequirement("R099", "Quantencomputer-Roadmap fuer Kryptografie."),
]


def _assess(items):
    llm = FakeLLM(AssessmentBatch(items=items))
    results = BidAssessor(llm).assess(REQUIREMENTS, [BID], {"bid-1": "angebot.pdf"})
    return {result["requirement_external_id"]: result for result in results}, llm


def test_grounded_verdicts_map_to_pass_and_fail() -> None:
    results, _ = _assess(
        [
            Assessment(index=0, verdict="satisfied", quote="gueltiges ISO-27001-Zertifikat fuer den Betriebsstandort"),
            Assessment(index=1, verdict="contradicted", quote="deckt 1 Mio. EUR je Schadensfall"),
        ]
    )

    assert results["R043"]["status"] == "PASS"
    assert results["R043"]["evidence_document"] == "angebot.pdf"
    assert results["R043"]["evidence_page"] == 3
    assert results["R031"]["status"] == "FAIL"
    assert results["R031"]["checks"][0]["evidence"][0]["page"] == 4


def test_no_retrieval_hit_is_missing_without_llm_judgement() -> None:
    results, llm = _assess([])

    assert results["R099"]["status"] == "MISSING"
    # Only requirements with candidate evidence were sent to the model.
    assert "Quantencomputer" not in llm.calls[0]["prompt"]


def test_unverifiable_quote_is_never_pass() -> None:
    results, _ = _assess([Assessment(index=0, verdict="satisfied", quote="Zertifikat liegt vor (invented)")])

    assert results["R043"]["status"] == "REVIEW"


def test_missing_or_insufficient_verdict_is_review() -> None:
    results, _ = _assess([Assessment(index=1, verdict="insufficient")])

    assert results["R043"]["status"] == "REVIEW"
    assert results["R031"]["status"] == "REVIEW"
