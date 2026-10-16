# app/product/compliance/check_engine.py

"""Deterministic check dispatcher.

Runs the appropriate checker (numeric, certificate, reference) for each of a
requirement's conditions, using extracted fields (keyed by field_name) as the
actual values. Produces one CheckVerdict per checkable condition.

Reference requirements are detected by a condition with check_type "reference"
or a field_name of "reference_count"; their criteria are assembled from the
requirement's conditions via build_reference_criteria() and validated against
the provided reference records in a single aggregate verdict.

Conditions with check_type "presence" or "consistency" are not handled here:
presence relies on evidence retrieval (the BM25 matcher); consistency is a
separate feature.
"""

from app.product.compliance.checkers import (
    check_certificate,
    check_numeric,
    check_references,
    parse_amount,
    parse_date,
)
from app.product.models.compliance import (
    CheckVerdict,
    Evidence,
    ExtractedField,
    ReferenceCriteria,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCondition,
)

REFERENCE_FIELD_NAMES = {
    "reference_count",
    "reference_min_value",
    "reference_max_age_years",
    "reference_public_sector",
}


def build_reference_criteria(
    requirement: Requirement,
) -> ReferenceCriteria:
    """Assemble ReferenceCriteria from a requirement's conditions.

    Recognised condition field_names:
      - reference_count (gte N)            -> min_count
      - reference_min_value (gte V)       -> min_value
      - reference_max_age_years (within Y) -> max_age_years
      - reference_public_sector (present)  -> require_public_sector
    """

    criteria = ReferenceCriteria()

    for condition in requirement.conditions:

        if condition.field_name is None:
            continue

        if (
            condition.field_name
            == "reference_count"
            and condition.operator
            == "gte"
        ):
            try:
                criteria.min_count = int(
                    float(
                        condition.expected_value
                    )
                )
            except (
                ValueError,
                TypeError,
            ):
                continue

        elif (
            condition.field_name
            == "reference_min_value"
            and condition.operator
            == "gte"
        ):
            value = parse_amount(
                condition.expected_value
            )
            if value is not None:
                criteria.min_value = value

        elif (
            condition.field_name
            == "reference_max_age_years"
            and condition.operator
            in ("within", "lte")
        ):
            try:
                criteria.max_age_years = int(
                    float(
                        condition.expected_value
                    )
                )
            except (
                ValueError,
                TypeError,
            ):
                continue

        elif (
            condition.field_name
            == "reference_public_sector"
            and condition.operator
            == "present"
        ):
            criteria.require_public_sector = (
                True
            )

    return criteria


def _is_reference_requirement(
    requirement: Requirement,
) -> bool:

    return any(
        condition.check_type
        == "reference"
        or condition.field_name
        == "reference_count"
        for condition in requirement.conditions
    )


class CheckEngine:

    def unverified_conditions(
        self,
        requirement: Requirement,
    ) -> list[RequirementCondition]:
        """
        Conditions that evaluate() produces no verdict
        for (presence, consistency, unknown check types).

        A requirement is only compliant when every
        condition was verified, so callers must not treat
        "all verdicts passed" as compliant while this list
        is non-empty.
        """

        is_reference = _is_reference_requirement(
            requirement
        )

        unverified = []

        for condition in requirement.conditions:

            if condition.check_type in (
                "numeric",
                "certificate",
            ):
                continue

            if is_reference and (
                condition.check_type
                == "reference"
                or condition.field_name
                in REFERENCE_FIELD_NAMES
            ):
                continue

            unverified.append(
                condition
            )

        return unverified

    def evaluate(
        self,
        requirement: Requirement,
        *,
        extracted_fields=None,
        reference_records=None,
        reference_date=None,
    ) -> list[CheckVerdict]:

        extracted_fields = (
            extracted_fields or {}
        )

        reference_records = list(
            reference_records or []
        )

        verdicts: list[CheckVerdict] = []

        is_reference_requirement = (
            _is_reference_requirement(
                requirement
            )
        )

        if is_reference_requirement:
            criteria = (
                build_reference_criteria(
                    requirement
                )
            )
            if reference_date is not None:
                criteria.reference_date = (
                    reference_date
                )
            verdict = check_references(
                criteria=criteria,
                references=(
                    reference_records
                ),
            )
            verdict.label = (
                "Reference project "
                "validation"
            )
            verdicts.append(verdict)

        for condition in requirement.conditions:

            check_type = (
                condition.check_type
            )

            if check_type == "numeric":

                if (
                    is_reference_requirement
                    and condition.field_name
                    in REFERENCE_FIELD_NAMES
                ):
                    continue

                field_value = (
                    extracted_fields.get(
                        condition.field_name
                    )
                    if condition.field_name
                    else None
                )

                actual = (
                    parse_amount(
                        field_value.value
                    )
                    if field_value
                    else None
                )

                expected = parse_amount(
                    condition.expected_value
                )

                evidence = (
                    [
                        Evidence(
                            document_name=(
                                field_value.document_name
                            ),
                            quote=(
                                field_value.source_quote
                            ),
                            page=field_value.page,
                        )
                    ]
                    if field_value
                    else []
                )

                verdict = check_numeric(
                    operator=(
                        condition.operator
                    ),
                    expected=expected,
                    actual=actual,
                    evidence=evidence,
                )
                verdict.label = (
                    condition.label
                )
                verdicts.append(verdict)

            elif check_type == "certificate":

                field_value = (
                    extracted_fields.get(
                        condition.field_name
                    )
                    if condition.field_name
                    else None
                )

                cert_expiry = (
                    parse_date(
                        field_value.value
                    )
                    if field_value
                    else None
                )

                required = parse_date(
                    condition.expected_value
                )

                evidence = (
                    [
                        Evidence(
                            document_name=(
                                field_value.document_name
                            ),
                            quote=(
                                field_value.source_quote
                            ),
                            page=field_value.page,
                        )
                    ]
                    if field_value
                    else []
                )

                verdict = check_certificate(
                    required_validity=(
                        required
                    ),
                    cert_expiry=cert_expiry,
                    evidence=evidence,
                )
                verdict.label = (
                    condition.label
                )
                verdicts.append(verdict)

        return verdicts
