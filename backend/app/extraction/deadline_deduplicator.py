from app.models.extraction import TenderDeadline


class DeadlineDeduplicator:

    @staticmethod
    def _normalize(
        value: str | None,
    ) -> str | None:

        if value is None:
            return None

        return " ".join(
            value.lower().split()
        )

    def _key(
        self,
        deadline: TenderDeadline,
    ) -> tuple:

        # ---------------------------------
        # Absolute date/time
        # ---------------------------------

        if deadline.temporal_kind == "absolute":

            return (
                "absolute",

                deadline.date.isoformat()
                if deadline.date
                else None,

                self._normalize(
                    deadline.raw_temporal_expression
                ),
            )

        # ---------------------------------
        # Date range
        # ---------------------------------

        if deadline.temporal_kind == "range":

            return (
                "range",

                deadline.start_date.isoformat()
                if deadline.start_date
                else None,

                deadline.end_date.isoformat()
                if deadline.end_date
                else None,

                self._normalize(
                    deadline.raw_temporal_expression
                ),
            )

        # ---------------------------------
        # Relative temporal constraint
        # ---------------------------------

        if deadline.temporal_kind == "relative":

            return (
                "relative",

                self._normalize(
                    deadline.relative_expression
                ),

                self._normalize(
                    deadline.relative_to
                ),

                self._normalize(
                    deadline.raw_temporal_expression
                ),
            )

        # Defensive fallback
        return (
            deadline.temporal_kind,

            self._normalize(
                deadline.raw_temporal_expression
            ),

            self._normalize(
                deadline.title
            ),
        )

    def deduplicate(
        self,
        deadlines: list[TenderDeadline],
    ) -> list[TenderDeadline]:

        unique: dict[
            tuple,
            TenderDeadline,
        ] = {}

        for deadline in deadlines:

            key = self._key(
                deadline
            )

            if key not in unique:
                unique[key] = deadline

        return list(
            unique.values()
        )