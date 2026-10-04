# app/product/validation/consistency.py

from dataclasses import dataclass


@dataclass
class ConsistencyResult:
    consistent: bool

    reason: str


class ConsistencyValidator:

    @staticmethod
    def equal(
        first,
        second,
    ) -> ConsistencyResult:

        consistent = (
            first == second
        )

        return ConsistencyResult(
            consistent=consistent,
            reason=(
                "Values are consistent."
                if consistent
                else
                "Values differ."
            ),
        )