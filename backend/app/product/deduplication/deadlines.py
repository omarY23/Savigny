# app/product/deduplication/deadlines.py

from app.product.models.deadlines import (
    TenderDeadline,
)


class DeadlineDeduplicator:

    @staticmethod
    def _normalize(
        value: str,
    ) -> str:

        return " ".join(
            value.casefold().split()
        )

    def _key(
        self,
        deadline: TenderDeadline,
    ) -> tuple:

        if (
            deadline.temporal_kind
            == "absolute"
        ):

            return (
                "absolute",
                self._normalize(
                    deadline.deadline_type
                ),
                deadline.date,
            )

        if (
            deadline.temporal_kind
            == "range"
        ):

            return (
                "range",
                self._normalize(
                    deadline.deadline_type
                ),
                deadline.start_date,
                deadline.end_date,
            )

        return (
            "relative",
            self._normalize(
                deadline.deadline_type
            ),
            self._normalize(
                deadline
                .relative_expression
                or ""
            ),
            self._normalize(
                deadline.relative_to
                or ""
            ),
        )

    def deduplicate(
        self,
        deadlines: list[
            TenderDeadline
        ],
    ) -> list[TenderDeadline]:

        merged = {}

        for deadline in deadlines:

            key = self._key(
                deadline
            )

            if key not in merged:
                merged[key] = deadline

        return list(
            merged.values()
        )