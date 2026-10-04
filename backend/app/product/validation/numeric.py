# app/product/validation/numeric.py

from dataclasses import dataclass


@dataclass
class NumericValidation:
    valid: bool

    expected: float

    actual: float | None

    reason: str


class NumericValidator:

    @staticmethod
    def minimum(
        *,
        actual: float | None,
        required: float,
    ) -> NumericValidation:

        if actual is None:

            return NumericValidation(
                valid=False,
                expected=required,
                actual=None,
                reason=(
                    "No numeric value provided."
                ),
            )

        valid = (
            actual >= required
        )

        return NumericValidation(
            valid=valid,
            expected=required,
            actual=actual,
            reason=(
                "Minimum satisfied."
                if valid
                else
                "Value is below minimum."
            ),
        )