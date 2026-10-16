# tests/product/test_contract_compliance.py

from datetime import date

from app.product.contract import (
    check_verdict_to_contract,
    compliance_check_to_contract,
)
from app.product.models.compliance import (
    CheckStatus,
    CheckVerdict,
    ComplianceCheck,
    ComplianceStatus,
    Evidence,
)


def test_check_verdict_to_contract_matches_requirement_check_in_shape() -> None:
    verdict = CheckVerdict(
        status=CheckStatus.FAIL,
        label="Annual revenue >= EUR 5M",
        reason="Value 4,600,000 does not satisfy gte 5,000,000.",
        check_type="numeric",
        expected_value="5,000,000",
        actual_value="4,600,000",
        evidence=[
            Evidence(
                document_name="annual_report.pdf",
                quote="2025 revenue: EUR 4.6 million",
                page=12,
                score=None,
            )
        ],
    )
    contract = check_verdict_to_contract(verdict)

    assert contract == {
        "check_type": "numeric",
        "label": "Annual revenue >= EUR 5M",
        "status": "FAIL",
        "reason": "Value 4,600,000 does not satisfy gte 5,000,000.",
        "expected_value": "5,000,000",
        "actual_value": "4,600,000",
        "evidence": [
            {
                "document_name": "annual_report.pdf",
                "quote": "2025 revenue: EUR 4.6 million",
                "page": 12,
                "score": None,
            }
        ],
    }


def test_compliance_check_to_contract_maps_rollup_and_checks() -> None:
    check = ComplianceCheck(
        requirement_id="REQ-7",
        requirement_title="Minimum annual revenue",
        status=ComplianceStatus.NON_COMPLIANT,
        reason="One or more deterministic checks failed.",
        evidence=[],
        checks=[
            CheckVerdict(
                status=CheckStatus.FAIL,
                label="Annual revenue >= EUR 5M",
                reason="Value 4,600,000 does not satisfy gte 5,000,000.",
                check_type="numeric",
                expected_value="5,000,000",
                actual_value="4,600,000",
            )
        ],
    )
    contract = compliance_check_to_contract(check)

    assert contract["requirement_external_id"] == "REQ-7"
    assert contract["status"] == "FAIL"  # NON_COMPLIANT -> FAIL
    assert contract["evidence_document"] == ""
    assert contract["evidence_page"] is None
    assert len(contract["checks"]) == 1
    assert contract["checks"][0]["status"] == "FAIL"
    assert contract["checks"][0]["check_type"] == "numeric"


def test_compliance_status_rollup_mapping() -> None:
    for source, expected in [
        (ComplianceStatus.COMPLIANT, "PASS"),
        (ComplianceStatus.NON_COMPLIANT, "FAIL"),
        (ComplianceStatus.MISSING, "MISSING"),
        (ComplianceStatus.REVIEW_REQUIRED, "REVIEW"),
        (ComplianceStatus.PARTIAL, "REVIEW"),
    ]:
        check = ComplianceCheck(
            requirement_id="REQ-1",
            requirement_title="x",
            status=source,
            reason="r",
        )
        assert compliance_check_to_contract(check)["status"] == expected
