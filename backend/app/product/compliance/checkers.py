# app/product/compliance/checkers.py

"""Deterministic compliance checkers.

These convert tender-side requirements (expected thresholds/dates/criteria) and
bid-side extracted values into PASS/FAIL/REVIEW/MISSING verdicts — the "wow"
that lets the system decide compliance instead of only surfacing evidence.

The checkers are pure functions over well-typed inputs (no LLM, no document
stack), so they are fully deterministic and unit-testable.
"""

import re
from datetime import date, datetime

from dateutil import parser as date_parser

from app.product.models.compliance import (
    CheckStatus,
    CheckVerdict,
    Evidence,
    ReferenceCriteria,
    ReferenceRecord,
)


_AMOUNT_WORDS = (
    ("million", 1_000_000.0),
    ("mio", 1_000_000.0),
    ("billion", 1_000_000_000.0),
    ("bn", 1_000_000_000.0),
    ("thousand", 1_000.0),
)

_AMOUNT_LETTERS = {
    "m": 1_000_000.0,
    "b": 1_000_000_000.0,
    "k": 1_000.0,
}

_OPERATORS = {
    "gte": lambda a, e: a >= e,
    "lte": lambda a, e: a <= e,
    "gt": lambda a, e: a > e,
    "lt": lambda a, e: a < e,
    "equals": lambda a, e: a == e,
}


def _fmt(value: float) -> str:
    return f"{value:,.0f}"


_GROUPED_NUMBER = re.compile(
    # 1 500 000 / 1'500'000 (space, NBSP, thin space or
    # apostrophe as thousands separator), optional decimals.
    r"\d{1,3}(?:[   ']\d{3})+(?:[.,]\d+)?"
)

_PLAIN_NUMBER = re.compile(
    r"\d[\d.,]*"
)


def _number_from_token(token: str) -> float | None:
    """Interpret one numeric token without assuming a locale.

    - Both "." and "," present: the last one is the decimal separator
      (1.500.000,50 / 1,500,000.50).
    - One separator kind occurring several times: thousands grouping
      (1.500.000 / 1,500,000).
    - One separator occurring once: decimal, unless followed by exactly
      three digits, which is read as thousands grouping (1.500 -> 1500,
      350,000 -> 350000, 4.6 -> 4.6, 1,5 -> 1.5).
    """

    token = token.strip(".,")

    for grouping in (" ", " ", " ", "'"):
        token = token.replace(grouping, "")

    if not token:
        return None

    has_dot = "." in token
    has_comma = "," in token

    if has_dot and has_comma:
        decimal = (
            "."
            if token.rfind(".") > token.rfind(",")
            else ","
        )
        thousands = "," if decimal == "." else "."
        token = token.replace(thousands, "").replace(decimal, ".")

    elif has_dot or has_comma:
        separator = "." if has_dot else ","
        parts = token.split(separator)

        if len(parts) > 2 or len(parts[-1]) == 3:
            # Thousands grouping: every group after the first must have
            # exactly three digits, otherwise the token is malformed.
            if any(len(part) != 3 for part in parts[1:]):
                return None
            token = "".join(parts)
        else:
            token = parts[0] + "." + parts[1]

    try:
        return float(token)
    except ValueError:
        return None


def parse_amount(text):
    """Parse a monetary/numeric amount from free text.

    Handles currency symbols (€/EUR/$/USD/£/GBP), thousands and decimal
    separators in both "1,500,000.50" and "1.500.000,50" conventions, space
    or apostrophe grouping, and multipliers (million/mio/billion/bn/thousand
    and single-letter m/b/k). Returns None when no amount can be parsed.

    A single separator followed by exactly three digits is read as thousands
    grouping ("1.500" -> 1500), which is how amounts are written in tenders.
    """
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    s = str(text).lower().strip()
    if not s:
        return None
    for token in ("€", "eur", "$", "usd", "£", "gbp"):
        s = s.replace(token, " ")
    s = s.strip()
    multiplier = 1.0
    for word, mult in _AMOUNT_WORDS:
        if word in s:
            multiplier = mult
            s = s.replace(word, " ")
    s = s.strip()

    match = _GROUPED_NUMBER.search(s) or _PLAIN_NUMBER.search(s)
    if not match:
        return None

    value = _number_from_token(match.group(0))
    if value is None:
        return None

    letter = re.match(
        r"\s*([mbk])(?![a-z])",
        s[match.end():],
    )
    if letter:
        value *= _AMOUNT_LETTERS[letter.group(1)]
    value *= multiplier
    return value


def parse_date(text):
    """Parse a date from free text.

    Handles German DD.MM.YYYY, ISO YYYY-MM-DD, and falls back to dateutil
    (day-first). Returns None when no date can be parsed.
    """
    if text is None:
        return None
    if isinstance(text, datetime):
        return text.date()
    if isinstance(text, date):
        return text
    s = str(text).strip()
    if not s:
        return None
    m = re.match(
        r"(\d{1,2})\.(\d{1,2})\.(\d{4})",
        s,
    )
    if m:
        try:
            return date(
                int(m.group(3)),
                int(m.group(2)),
                int(m.group(1)),
            )
        except ValueError:
            return None
    m = re.match(
        r"(\d{4})-(\d{1,2})-(\d{1,2})",
        s,
    )
    if m:
        try:
            return date(
                int(m.group(1)),
                int(m.group(2)),
                int(m.group(3)),
            )
        except ValueError:
            return None
    try:
        return date_parser.parse(
            s,
            dayfirst=True,
        ).date()
    except (ValueError, OverflowError, TypeError):
        return None


def check_numeric(
    *,
    operator,
    expected,
    actual,
    evidence=None,
):
    """Compare an actual numeric value against an expected threshold."""

    verdict_evidence = list(
        evidence or []
    )

    if expected is None:
        return CheckVerdict(
            status=(
                CheckStatus.REVIEW
            ),
            reason=(
                "The required threshold "
                "could not be parsed."
            ),
            check_type="numeric",
            actual_value=(
                ""
                if actual is None
                else _fmt(actual)
            ),
            evidence=verdict_evidence,
        )

    if actual is None:
        return CheckVerdict(
            status=(
                CheckStatus.MISSING
            ),
            reason=(
                "No numeric value was "
                "found in the bid "
                "documents."
            ),
            check_type="numeric",
            expected_value=_fmt(
                expected
            ),
            evidence=verdict_evidence,
        )

    op = _OPERATORS.get(
        operator
    )

    if op is None:
        return CheckVerdict(
            status=(
                CheckStatus.REVIEW
            ),
            reason=(
                f"Unknown operator "
                f"{operator!r}."
            ),
            check_type="numeric",
            expected_value=_fmt(
                expected
            ),
            actual_value=_fmt(actual),
            evidence=verdict_evidence,
        )

    satisfied = op(
        actual,
        expected,
    )

    return CheckVerdict(
        status=(
            CheckStatus.PASS
            if satisfied
            else CheckStatus.FAIL
        ),
        reason=(
            f"Value {_fmt(actual)} "
            f"satisfies {operator} "
            f"{_fmt(expected)}."
            if satisfied
            else f"Value {_fmt(actual)} "
            f"does not satisfy "
            f"{operator} "
            f"{_fmt(expected)}."
        ),
        check_type="numeric",
        expected_value=_fmt(
            expected
        ),
        actual_value=_fmt(actual),
        evidence=verdict_evidence,
    )


def check_certificate(
    *,
    required_validity,
    cert_expiry,
    evidence=None,
):
    """Check a certificate's expiry against a required validity date."""

    verdict_evidence = list(
        evidence or []
    )

    if required_validity is None:
        return CheckVerdict(
            status=(
                CheckStatus.REVIEW
            ),
            reason=(
                "The required validity "
                "date could not be "
                "parsed."
            ),
            check_type="certificate",
            actual_value=(
                ""
                if cert_expiry is None
                else str(cert_expiry)
            ),
            evidence=verdict_evidence,
        )

    if cert_expiry is None:
        return CheckVerdict(
            status=(
                CheckStatus.MISSING
            ),
            reason=(
                "No certificate "
                "expiration date was "
                "found."
            ),
            check_type="certificate",
            expected_value=str(
                required_validity
            ),
            evidence=verdict_evidence,
        )

    satisfied = (
        cert_expiry
        >= required_validity
    )

    return CheckVerdict(
        status=(
            CheckStatus.PASS
            if satisfied
            else CheckStatus.FAIL
        ),
        reason=(
            f"Certificate is valid "
            f"through "
            f"{required_validity} "
            f"(expires {cert_expiry})."
            if satisfied
            else f"Certificate expires "
            f"{cert_expiry}, before "
            f"the required validity "
            f"date {required_validity}."
        ),
        check_type="certificate",
        expected_value=str(
            required_validity
        ),
        actual_value=str(
            cert_expiry
        ),
        evidence=verdict_evidence,
    )


def check_references(
    *,
    criteria: ReferenceCriteria,
    references: list[ReferenceRecord],
):
    """Validate a list of reference projects against the tender criteria.

    Each reference is checked for: public-sector customer (if required),
    minimum project value, and maximum age. Produces an aggregate verdict
    with per-reference evidence:

    - MISSING when no reference was provided at all.
    - PASS when enough references satisfy every criterion.
    - REVIEW when the minimum could still be reached by references whose
      data is incomplete (unverifiable is not the same as non-compliant).
    - FAIL otherwise.

    At least one valid reference is always required, even when the tender
    states no explicit count. Only data needed by an active criterion is
    reported as missing; an age limit without a reference date cannot be
    verified and is reported as such.
    """

    references = list(
        references or []
    )

    required = max(
        criteria.min_count,
        1,
    )

    if not references:
        return CheckVerdict(
            status=CheckStatus.MISSING,
            reason=(
                "No reference projects were "
                f"provided (minimum {required})."
            ),
            check_type="reference",
            expected_value=str(required),
            actual_value="0",
        )

    age_check_active = (
        criteria.max_age_years
        is not None
    )

    per_ref = []

    valid = 0
    unverifiable = 0

    for index, ref in enumerate(
        references
    ):

        reasons = []

        if (
            criteria.require_public_sector
            and ref.is_public_sector
            is False
        ):
            reasons.append(
                "customer is not "
                "public sector"
            )

        if (
            criteria.min_value
            is not None
            and ref.project_value
            is not None
            and ref.project_value
            < criteria.min_value
        ):
            reasons.append(
                f"project value "
                f"{_fmt(ref.project_value)} "
                f"below minimum "
                f"{_fmt(criteria.min_value)}"
            )

        if (
            age_check_active
            and criteria.reference_date
            is not None
            and ref.project_year
            is not None
        ):
            age = (
                criteria.reference_date.year
                - ref.project_year
            )
            if age > criteria.max_age_years:
                reasons.append(
                    f"project is {age} "
                    f"years old, exceeds "
                    f"{criteria.max_age_years} "
                    f"year limit"
                )

        missing = []

        if (
            criteria.min_value is not None
            and ref.project_value is None
        ):
            missing.append("value")

        if age_check_active:

            if ref.project_year is None:
                missing.append("year")

            if criteria.reference_date is None:
                missing.append(
                    "reference date for age check"
                )

        if (
            criteria.require_public_sector
            and ref.is_public_sector is None
        ):
            missing.append(
                "public sector flag"
            )

        if reasons:
            # A violated criterion fails regardless of
            # other missing data.
            status = CheckStatus.FAIL

            if missing:
                reasons.append(
                    f"missing data: "
                    f"{', '.join(missing)}"
                )

        elif missing:
            status = CheckStatus.REVIEW
            reasons.append(
                f"missing data: "
                f"{', '.join(missing)}"
            )

        else:
            status = CheckStatus.PASS

        if status == CheckStatus.PASS:
            valid += 1

        elif status == CheckStatus.REVIEW:
            unverifiable += 1

        per_ref.append(
            (
                index,
                status,
                reasons,
                ref,
            )
        )

    if valid >= required:
        status = CheckStatus.PASS
        summary = (
            f"{valid} of "
            f"{len(references)} "
            f"references satisfy "
            f"the criteria "
            f"(minimum "
            f"{required})."
        )
    elif valid + unverifiable >= required:
        status = CheckStatus.REVIEW
        summary = (
            f"{valid} of "
            f"{len(references)} "
            f"references satisfy "
            f"the criteria; "
            f"{unverifiable} more could not "
            f"be verified (minimum "
            f"{required})."
        )
    else:
        status = CheckStatus.FAIL
        summary = (
            f"Only {valid} of "
            f"{len(references)} "
            f"references satisfy "
            f"the criteria "
            f"(minimum "
            f"{required} "
            f"required)."
        )

    lines = [summary]

    evidence = []

    for index, st, reasons, ref in per_ref:
        detail = (
            f"Reference "
            f"{index + 1}: {st.value}"
        )
        if reasons:
            detail += (
                f" - {'; '.join(reasons)}"
            )
        lines.append(detail)
        evidence.append(
            Evidence(
                document_name=(
                    ref.document_name
                ),
                quote=ref.quote,
                page=ref.page,
            )
        )

    return CheckVerdict(
        status=status,
        reason="\n".join(lines),
        check_type="reference",
        expected_value=str(required),
        actual_value=str(valid),
        evidence=evidence,
    )
