# app/product/compliance/engine.py

from __future__ import annotations

from typing import TYPE_CHECKING

from app.product.compliance.check_engine import (
    CheckEngine,
)
from app.product.models.compliance import (
    CheckStatus,
    ComplianceCheck,
    ComplianceStatus,
)
from app.product.models.requirements import (
    Requirement,
)

if TYPE_CHECKING:
    from app.product.compliance.matcher import (
        EvidenceMatcher,
    )


class ComplianceEngine:
    """Evaluates a requirement's compliance.

    When extracted fields / reference records are provided, runs the
    deterministic CheckEngine to emit granular PASS/FAIL/REVIEW/MISSING
    verdicts (one per checkable condition) and derives a rollup status.

    Otherwise falls back to BM25 evidence matching, returning MISSING (no
    evidence) or REVIEW_REQUIRED (potential evidence found) — the original
    conservative behaviour.
    """

    def __init__(
        self,
        matcher: EvidenceMatcher | None,
    ):

        self.matcher = matcher

        self.check_engine = CheckEngine()

    def evaluate(
        self,
        requirement: Requirement,
        *,
        extracted_fields=None,
        reference_records=None,
        reference_date=None,
    ) -> ComplianceCheck:

        verdicts: list = []

        if (
            extracted_fields
            or reference_records
        ):

            verdicts = (
                self.check_engine.evaluate(
                    requirement,
                    extracted_fields=(
                        extracted_fields
                    ),
                    reference_records=(
                        reference_records
                    ),
                    reference_date=(
                        reference_date
                    ),
                )
            )

        if verdicts:

            statuses = [
                v.status for v in verdicts
            ]

            unverified = (
                self.check_engine
                .unverified_conditions(
                    requirement
                )
            )

            evidence = []

            if all(
                s == CheckStatus.PASS
                for s in statuses
            ) and not unverified:
                status = (
                    ComplianceStatus.COMPLIANT
                )
                reason = (
                    "All deterministic "
                    "checks passed."
                )
            elif all(
                s == CheckStatus.PASS
                for s in statuses
            ):
                # Never compliant while some conditions
                # were not checked at all.
                status = (
                    ComplianceStatus.REVIEW_REQUIRED
                )
                labels = "; ".join(
                    condition.label
                    for condition in unverified
                )
                reason = (
                    "All deterministic checks "
                    "passed, but "
                    f"{len(unverified)} "
                    "condition(s) could not be "
                    "verified automatically: "
                    f"{labels}"
                )
                if self.matcher is not None:
                    evidence = self.matcher.match(
                        requirement
                    )
            elif any(
                s == CheckStatus.FAIL
                for s in statuses
            ):
                status = (
                    ComplianceStatus.NON_COMPLIANT
                )
                reason = (
                    "One or more "
                    "deterministic checks "
                    "failed."
                )
            elif any(
                s == CheckStatus.MISSING
                for s in statuses
            ):
                status = (
                    ComplianceStatus.MISSING
                )
                reason = (
                    "Required evidence is "
                    "missing for one or "
                    "more checks."
                )
            else:
                status = (
                    ComplianceStatus.REVIEW_REQUIRED
                )
                reason = (
                    "Some checks require "
                    "manual review."
                )

            return ComplianceCheck(
                requirement_id=(
                    requirement.requirement_id
                ),
                requirement_title=(
                    requirement.title
                ),
                status=status,
                reason=reason,
                evidence=evidence,
                checks=verdicts,
            )

        if self.matcher is None:

            return ComplianceCheck(
                requirement_id=(
                    requirement.requirement_id
                ),
                requirement_title=(
                    requirement.title
                ),
                status=(
                    ComplianceStatus.REVIEW_REQUIRED
                ),
                reason=(
                    "No deterministic check "
                    "applies and no evidence "
                    "retrieval is configured."
                ),
                evidence=[],
                checks=[],
            )

        evidence = (
            self.matcher.match(
                requirement
            )
        )

        if not evidence:

            return ComplianceCheck(
                requirement_id=(
                    requirement.requirement_id
                ),
                requirement_title=(
                    requirement.title
                ),
                status=(
                    ComplianceStatus.MISSING
                ),
                reason=(
                    "No potentially relevant "
                    "evidence was found."
                ),
                evidence=[],
                checks=[],
            )

        return ComplianceCheck(
            requirement_id=(
                requirement.requirement_id
            ),
            requirement_title=(
                requirement.title
            ),
            status=(
                ComplianceStatus.REVIEW_REQUIRED
            ),
            reason=(
                "Potential evidence was "
                "found, but semantic "
                "compliance has not yet "
                "been verified."
            ),
            evidence=evidence,
            checks=[],
        )
