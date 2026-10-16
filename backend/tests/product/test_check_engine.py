# tests/product/test_check_engine.py

from datetime import date

from app.product.compliance.check_engine import (
    CheckEngine,
    build_reference_criteria,
)
from app.product.compliance.engine import (
    ComplianceEngine,
)
from app.product.models.compliance import (
    CheckStatus,
    ComplianceStatus,
    ExtractedField,
    ReferenceRecord,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCategory,
    RequirementCondition,
    RequirementType,
)


def _requirement(title, description, conditions):
    return Requirement(
        requirement_id="REQ-1",
        title=title,
        description=description,
        requirement_type=RequirementType.REQUIRED,
        category=RequirementCategory.FINANCIAL,
        conditions=conditions,
    )


# ---------- CheckEngine: numeric ----------


def test_check_engine_numeric_uses_extracted_field() -> None:
    requirement = _requirement(
        "Minimum annual revenue",
        "Minimum annual revenue of EUR 5 million.",
        [
            RequirementCondition(
                label="Annual revenue >= EUR 5M",
                operator="gte",
                expected_value="5000000",
                check_type="numeric",
                field_name="annual_revenue",
            )
        ],
    )
    extracted = {
        "annual_revenue": ExtractedField(
            field_name="annual_revenue",
            value="€4.6 million",
            source_quote="2025 revenue: EUR 4.6 million",
            page=12,
            document_name="annual_report.pdf",
        )
    }

    verdicts = CheckEngine().evaluate(requirement, extracted_fields=extracted)

    assert len(verdicts) == 1
    assert verdicts[0].status == CheckStatus.FAIL
    assert verdicts[0].actual_value == "4,600,000"
    assert verdicts[0].expected_value == "5,000,000"
    assert verdicts[0].label == "Annual revenue >= EUR 5M"
    assert verdicts[0].evidence[0].document_name == "annual_report.pdf"


def test_check_engine_numeric_missing_when_no_field() -> None:
    requirement = _requirement(
        "Insurance",
        "Insurance coverage of at least EUR 2 million.",
        [
            RequirementCondition(
                label="Insurance amount >= 2M",
                operator="gte",
                expected_value="2000000",
                check_type="numeric",
                field_name="insurance_amount",
            )
        ],
    )
    verdicts = CheckEngine().evaluate(requirement, extracted_fields={})
    assert verdicts[0].status == CheckStatus.MISSING


# ---------- CheckEngine: certificate ----------


def test_check_engine_certificate_compares_dates() -> None:
    requirement = _requirement(
        "ISO 27001 certificate",
        "Certificate must be valid through contract start 2027-01-01.",
        [
            RequirementCondition(
                label="Certificate valid through 2027-01-01",
                operator="gte",
                expected_value="2027-01-01",
                check_type="certificate",
                field_name="cert_expiry",
            )
        ],
    )
    extracted = {
        "cert_expiry": ExtractedField(
            field_name="cert_expiry",
            value="15.11.2026",
            source_quote="Valid until 15.11.2026",
            page=1,
            document_name="iso27001.pdf",
        )
    }

    verdicts = CheckEngine().evaluate(requirement, extracted_fields=extracted)

    assert len(verdicts) == 1
    assert verdicts[0].status == CheckStatus.FAIL
    assert verdicts[0].label == "Certificate valid through 2027-01-01"


# ---------- CheckEngine: references ----------


def test_build_reference_criteria_assembles_from_conditions() -> None:
    requirement = _requirement(
        "References",
        "3 comparable public-sector projects within 5 years, min value EUR 500,000.",
        [
            RequirementCondition(label="count", operator="gte", expected_value="3", check_type="numeric", field_name="reference_count"),
            RequirementCondition(label="value", operator="gte", expected_value="500000", check_type="numeric", field_name="reference_min_value"),
            RequirementCondition(label="age", operator="within", expected_value="5", check_type="numeric", field_name="reference_max_age_years"),
            RequirementCondition(label="public", operator="present", check_type="presence", field_name="reference_public_sector"),
        ],
    )
    criteria = build_reference_criteria(requirement)
    assert criteria.min_count == 3
    assert criteria.min_value == 500_000.0
    assert criteria.max_age_years == 5
    assert criteria.require_public_sector is True


def test_check_engine_reference_runs_aggregate_and_skips_per_criteria() -> None:
    requirement = _requirement(
        "References",
        "3 comparable public-sector projects within 5 years, min value EUR 500,000.",
        [
            RequirementCondition(label="count", operator="gte", expected_value="3", check_type="numeric", field_name="reference_count"),
            RequirementCondition(label="value", operator="gte", expected_value="500000", check_type="numeric", field_name="reference_min_value"),
            RequirementCondition(label="age", operator="within", expected_value="5", check_type="numeric", field_name="reference_max_age_years"),
            RequirementCondition(label="public", operator="present", check_type="presence", field_name="reference_public_sector"),
        ],
    )
    references = [
        ReferenceRecord(customer="City of Bonn", project_value=780_000.0, project_year=2024, is_public_sector=True),
        ReferenceRecord(customer="Private GmbH", project_value=1_200_000.0, project_year=2025, is_public_sector=False),
        ReferenceRecord(customer="City of Cologne", project_value=350_000.0, project_year=2023, is_public_sector=True),
    ]

    verdicts = CheckEngine().evaluate(
        requirement,
        extracted_fields={},
        reference_records=references,
        reference_date=date(2026, 1, 1),
    )

    # only the single aggregate verdict; per-criteria numeric conditions are skipped
    assert len(verdicts) == 1
    assert verdicts[0].check_type == "reference"
    assert verdicts[0].status == CheckStatus.FAIL
    assert verdicts[0].label == "Reference project validation"
    assert "Only 1 of 3" in verdicts[0].reason
    assert len(verdicts[0].evidence) == 3


# ---------- ComplianceEngine: deterministic path (matcher=None) ----------


def test_compliance_engine_runs_deterministic_checks_when_fields_provided() -> None:
    requirement = _requirement(
        "Minimum annual revenue",
        "Minimum annual revenue of EUR 5 million.",
        [
            RequirementCondition(
                label="Annual revenue >= EUR 5M",
                operator="gte",
                expected_value="5000000",
                check_type="numeric",
                field_name="annual_revenue",
            )
        ],
    )
    extracted = {
        "annual_revenue": ExtractedField(
            field_name="annual_revenue",
            value="€4.6 million",
            document_name="annual_report.pdf",
        )
    }

    engine = ComplianceEngine(matcher=None)
    check = engine.evaluate(requirement, extracted_fields=extracted)

    assert check.status == ComplianceStatus.NON_COMPLIANT
    assert len(check.checks) == 1
    assert check.checks[0].status == CheckStatus.FAIL


def test_compliance_engine_compliant_when_all_pass() -> None:
    requirement = _requirement(
        "Insurance",
        "Insurance coverage of at least EUR 2 million.",
        [
            RequirementCondition(
                label="Insurance amount >= 2M",
                operator="gte",
                expected_value="2000000",
                check_type="numeric",
                field_name="insurance_amount",
            )
        ],
    )
    extracted = {
        "insurance_amount": ExtractedField(
            field_name="insurance_amount",
            value="€5,000,000",
            document_name="insurance.pdf",
        )
    }

    engine = ComplianceEngine(matcher=None)
    check = engine.evaluate(requirement, extracted_fields=extracted)

    assert check.status == ComplianceStatus.COMPLIANT
    assert check.checks[0].status == CheckStatus.PASS


# ---------- ComplianceEngine: unverified conditions ----------


def test_compliance_engine_not_compliant_while_conditions_unverified() -> None:
    requirement = _requirement(
        "Insurance",
        "Insurance of at least EUR 2 million; policy must be provided.",
        [
            RequirementCondition(
                label="Insurance amount >= 2M",
                operator="gte",
                expected_value="2000000",
                check_type="numeric",
                field_name="insurance_amount",
            ),
            RequirementCondition(
                label="Insurance policy provided",
                operator="present",
            ),
        ],
    )
    extracted = {
        "insurance_amount": ExtractedField(
            field_name="insurance_amount",
            value="€5,000,000",
        )
    }

    check = ComplianceEngine(matcher=None).evaluate(
        requirement,
        extracted_fields=extracted,
    )

    assert check.status == ComplianceStatus.REVIEW_REQUIRED
    assert "Insurance policy provided" in check.reason


def test_unverified_conditions_excludes_reference_criteria() -> None:
    requirement = _requirement(
        "References",
        "3 public-sector references.",
        [
            RequirementCondition(label="count", operator="gte", expected_value="3", check_type="numeric", field_name="reference_count"),
            RequirementCondition(label="public", operator="present", check_type="presence", field_name="reference_public_sector"),
            RequirementCondition(label="contact person", operator="present"),
        ],
    )

    unverified = CheckEngine().unverified_conditions(requirement)

    assert [condition.label for condition in unverified] == ["contact person"]


def test_compliance_engine_without_matcher_or_checks_requires_review() -> None:
    requirement = _requirement("Plan", "Provide a plan.", [])

    check = ComplianceEngine(matcher=None).evaluate(requirement)

    assert check.status == ComplianceStatus.REVIEW_REQUIRED


def test_legacy_present_check_type_is_normalized() -> None:
    condition = RequirementCondition(label="x", check_type="present", field_name="")

    assert condition.check_type == "presence"
    assert condition.field_name is None
