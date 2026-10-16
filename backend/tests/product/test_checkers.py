# tests/product/test_checkers.py

from datetime import date

from app.product.compliance.checkers import (
    check_certificate,
    check_numeric,
    check_references,
    parse_amount,
    parse_date,
)
from app.product.models.compliance import (
    CheckStatus,
    ReferenceCriteria,
    ReferenceRecord,
)


# ---------- parse_amount ----------


def test_parse_amount_handles_currency_and_thousands() -> None:
    assert parse_amount("€5,000,000") == 5_000_000.0
    assert parse_amount("€4.6 million") == 4_600_000.0
    assert parse_amount("4.6m") == 4_600_000.0
    assert parse_amount("350,000") == 350_000.0
    assert parse_amount("€2 million") == 2_000_000.0
    assert parse_amount("500000") == 500_000.0
    assert parse_amount(4600000) == 4_600_000.0


def test_parse_amount_returns_none_for_unparseable() -> None:
    assert parse_amount(None) is None
    assert parse_amount("") is None
    assert parse_amount("no amount here") is None


# ---------- parse_date ----------


def test_parse_date_handles_german_and_iso() -> None:
    assert parse_date("15.11.2026") == date(2026, 11, 15)
    assert parse_date("01.01.2027") == date(2027, 1, 1)
    assert parse_date("2027-01-01") == date(2027, 1, 1)


def test_parse_date_returns_none_for_unparseable() -> None:
    assert parse_date(None) is None
    assert parse_date("") is None
    assert parse_date("no date here") is None


# ---------- check_numeric ----------


def test_numeric_fail_when_actual_below_minimum() -> None:
    verdict = check_numeric(operator="gte", expected=5_000_000.0, actual=4_600_000.0)
    assert verdict.status == CheckStatus.FAIL
    assert "does not satisfy" in verdict.reason
    assert verdict.expected_value == "5,000,000"
    assert verdict.actual_value == "4,600,000"


def test_numeric_pass_when_actual_meets_minimum() -> None:
    verdict = check_numeric(operator="gte", expected=2_000_000.0, actual=5_000_000.0)
    assert verdict.status == CheckStatus.PASS
    assert "satisfies" in verdict.reason


def test_numeric_missing_when_no_actual() -> None:
    verdict = check_numeric(operator="gte", expected=5_000_000.0, actual=None)
    assert verdict.status == CheckStatus.MISSING


def test_numeric_review_when_expected_unparseable() -> None:
    verdict = check_numeric(operator="gte", expected=None, actual=4_600_000.0)
    assert verdict.status == CheckStatus.REVIEW


def test_numeric_review_for_unknown_operator() -> None:
    verdict = check_numeric(operator="approx", expected=5.0, actual=4.0)
    assert verdict.status == CheckStatus.REVIEW


# ---------- check_certificate ----------


def test_certificate_fail_when_expires_before_required_validity() -> None:
    verdict = check_certificate(
        required_validity=date(2027, 1, 1),
        cert_expiry=date(2026, 11, 15),
    )
    assert verdict.status == CheckStatus.FAIL
    assert "before the required validity date" in verdict.reason


def test_certificate_pass_when_valid_through_required_date() -> None:
    verdict = check_certificate(
        required_validity=date(2026, 1, 1),
        cert_expiry=date(2026, 11, 15),
    )
    assert verdict.status == CheckStatus.PASS


def test_certificate_missing_when_no_expiry() -> None:
    verdict = check_certificate(
        required_validity=date(2027, 1, 1),
        cert_expiry=None,
    )
    assert verdict.status == CheckStatus.MISSING


# ---------- check_references ----------


def _criteria() -> ReferenceCriteria:
    return ReferenceCriteria(
        min_count=3,
        max_age_years=5,
        min_value=500_000.0,
        require_public_sector=True,
        reference_date=date(2026, 1, 1),
    )


def test_references_fail_with_private_and_low_value_references() -> None:
    references = [
        ReferenceRecord(
            customer="City of Bonn",
            project_value=780_000.0,
            project_year=2024,
            is_public_sector=True,
            document_name="references.docx",
            quote="City of Bonn, EUR 780,000, 2024",
        ),
        ReferenceRecord(
            customer="Private GmbH",
            project_value=1_200_000.0,
            project_year=2025,
            is_public_sector=False,
            document_name="references.docx",
            quote="Private GmbH, EUR 1.2M, 2025",
        ),
        ReferenceRecord(
            customer="City of Cologne",
            project_value=350_000.0,
            project_year=2023,
            is_public_sector=True,
            document_name="references.docx",
            quote="City of Cologne, EUR 350,000, 2023",
        ),
    ]
    verdict = check_references(criteria=_criteria(), references=references)

    assert verdict.status == CheckStatus.FAIL
    assert "Only 1 of 3" in verdict.reason
    # per-reference details
    assert "Reference 1: PASS" in verdict.reason
    assert "not public sector" in verdict.reason  # reference 2
    assert "below minimum" in verdict.reason  # reference 3
    assert len(verdict.evidence) == 3


def test_references_pass_when_enough_valid() -> None:
    references = [
        ReferenceRecord(customer="City A", project_value=600_000.0, project_year=2024, is_public_sector=True),
        ReferenceRecord(customer="City B", project_value=700_000.0, project_year=2023, is_public_sector=True),
        ReferenceRecord(customer="City C", project_value=800_000.0, project_year=2025, is_public_sector=True),
    ]
    verdict = check_references(criteria=_criteria(), references=references)
    assert verdict.status == CheckStatus.PASS
    assert "3 of 3" in verdict.reason


def test_references_review_when_data_missing() -> None:
    references = [
        ReferenceRecord(customer="City A", project_value=None, project_year=2024, is_public_sector=True),
    ]
    verdict = check_references(criteria=_criteria(), references=references)
    # aggregate fails (0 valid < 3), and the single reference is REVIEW due to missing value
    assert verdict.status == CheckStatus.FAIL
    assert "REVIEW" in verdict.reason
    assert "missing data: value" in verdict.reason


# ---------- parse_amount: locale-independent separators ----------


def test_parse_amount_handles_dot_thousands_and_comma_decimals() -> None:
    assert parse_amount("1.500.000 €") == 1_500_000.0
    assert parse_amount("1.500 €") == 1_500.0
    assert parse_amount("1,5 Mio") == 1_500_000.0
    assert parse_amount("1.500.000,50 EUR") == 1_500_000.5
    assert parse_amount("1,500,000.50") == 1_500_000.5


def test_parse_amount_handles_space_and_apostrophe_grouping() -> None:
    assert parse_amount("1 500 000 EUR") == 1_500_000.0
    assert parse_amount("1'500'000") == 1_500_000.0


def test_parse_amount_rejects_malformed_grouping() -> None:
    assert parse_amount("12.34.5") is None


# ---------- check_references: conservative aggregation ----------


def test_references_missing_when_none_provided() -> None:
    verdict = check_references(criteria=ReferenceCriteria(), references=[])
    assert verdict.status == CheckStatus.MISSING


def test_references_require_at_least_one_valid_without_explicit_count() -> None:
    criteria = ReferenceCriteria(require_public_sector=True)
    private = ReferenceRecord(customer="GmbH", is_public_sector=False)

    verdict = check_references(criteria=criteria, references=[private])

    assert verdict.status == CheckStatus.FAIL


def test_references_review_when_minimum_reachable_with_incomplete_data() -> None:
    references = [
        ReferenceRecord(customer="City A", project_value=600_000.0, project_year=2024, is_public_sector=True),
        ReferenceRecord(customer="City B", project_value=700_000.0, project_year=2023, is_public_sector=True),
        # Value unknown: cannot be verified, but not a violation.
        ReferenceRecord(customer="City C", project_value=None, project_year=2025, is_public_sector=True),
    ]

    verdict = check_references(criteria=_criteria(), references=references)

    assert verdict.status == CheckStatus.REVIEW
    assert "could not be verified" in verdict.reason


def test_references_only_report_data_needed_by_active_criteria() -> None:
    criteria = ReferenceCriteria(min_count=1)
    reference = ReferenceRecord(customer="Any")

    verdict = check_references(criteria=criteria, references=[reference])

    assert verdict.status == CheckStatus.PASS


def test_references_age_limit_without_reference_date_is_unverifiable() -> None:
    criteria = ReferenceCriteria(min_count=1, max_age_years=5)
    reference = ReferenceRecord(customer="City", project_year=2010)

    verdict = check_references(criteria=criteria, references=[reference])

    assert verdict.status == CheckStatus.REVIEW
    assert "reference date" in verdict.reason
