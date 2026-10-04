# app/product/compliance/engine.py

from app.product.compliance.matcher import (
    EvidenceMatcher,
)

from app.product.models.compliance import (
    ComplianceCheck,
    ComplianceStatus,
)

from app.product.models.requirements import (
    Requirement,
)


class ComplianceEngine:

    def __init__(
        self,
        matcher: EvidenceMatcher,
    ):

        self.matcher = matcher

    def evaluate(
        self,
        requirement: Requirement,
    ) -> ComplianceCheck:

        evidence = (
            self.matcher.match(
                requirement
            )
        )

        if not evidence:

            return ComplianceCheck(
                requirement_id=(
                    requirement
                    .requirement_id
                ),
                requirement_title=(
                    requirement.title
                ),
                status=(
                    ComplianceStatus
                    .MISSING
                ),
                reason=(
                    "No potentially relevant "
                    "evidence was found."
                ),
                evidence=[],
            )

        return ComplianceCheck(
            requirement_id=(
                requirement
                .requirement_id
            ),
            requirement_title=(
                requirement.title
            ),
            status=(
                ComplianceStatus
                .REVIEW_REQUIRED
            ),
            reason=(
                "Potential evidence was found, "
                "but semantic compliance has "
                "not yet been verified."
            ),
            evidence=evidence,
        )