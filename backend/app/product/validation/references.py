# app/product/validation/references.py

from dataclasses import dataclass


@dataclass
class ReferenceValidation:
    valid: bool

    count: int

    required_count: int

    reason: str


class ReferenceValidator:

    @staticmethod
    def minimum_count(
        *,
        references: list,
        required_count: int,
    ) -> ReferenceValidation:

        count = len(
            references
        )

        valid = (
            count >= required_count
        )

        return ReferenceValidation(
            valid=valid,
            count=count,
            required_count=(
                required_count
            ),
            reason=(
                "Reference count satisfied."
                if valid
                else
                "Insufficient references."
            ),
        )