import re
from datetime import date, datetime

from app.models.extraction import TenderDeadline


class DeadlineValidator:

    @staticmethod
    def _extract_dates(
        text: str,
    ) -> set[date]:

        dates: set[date] = set()

        # DD.MM.YYYY / DD-MM-YYYY / DD/MM/YYYY
        european_pattern = re.compile(
            r"\b"
            r"(\d{1,2})"
            r"[./-]"
            r"(\d{1,2})"
            r"[./-]"
            r"(\d{4})"
            r"\b"
        )

        for match in european_pattern.finditer(
            text
        ):
            day = int(match.group(1))
            month = int(match.group(2))
            year = int(match.group(3))

            try:
                dates.add(
                    date(
                        year,
                        month,
                        day,
                    )
                )
            except ValueError:
                pass

        # YYYY-MM-DD
        iso_pattern = re.compile(
            r"\b"
            r"(\d{4})"
            r"-"
            r"(\d{1,2})"
            r"-"
            r"(\d{1,2})"
            r"\b"
        )

        for match in iso_pattern.finditer(
            text
        ):
            year = int(match.group(1))
            month = int(match.group(2))
            day = int(match.group(3))

            try:
                dates.add(
                    date(
                        year,
                        month,
                        day,
                    )
                )
            except ValueError:
                pass

        return dates

    @staticmethod
    def _normalize(
        text: str,
    ) -> str:

        return " ".join(
            text.lower().split()
        )

    def _relative_grounded(
        self,
        expression: str,
        source_text: str,
    ) -> bool:

        expression = self._normalize(
            expression
        )

        source = self._normalize(
            source_text
        )

        if not expression:
            return False

        if expression in source:
            return True

        expression_tokens = {
            token
            for token in expression.split()
            if len(token) >= 3
        }

        source_tokens = set(
            source.split()
        )

        if not expression_tokens:
            return False

        overlap = (
            len(
                expression_tokens
                & source_tokens
            )
            / len(expression_tokens)
        )

        return overlap >= 0.5

    def validate(
        self,
        deadline: TenderDeadline,
        source_text: str,
    ) -> bool:

        source_dates = self._extract_dates(
            source_text
        )

        # --------------------------------
        # Absolute date
        # --------------------------------

        if (
            deadline.temporal_kind
            == "absolute"
        ):

            if deadline.date is None:
                return False

            return (
                deadline.date.date()
                in source_dates
            )

        # --------------------------------
        # Date range
        # --------------------------------

        if (
            deadline.temporal_kind
            == "range"
        ):

            if (
                deadline.start_date is None
                or deadline.end_date is None
            ):
                return False

            if (
                deadline.start_date
                > deadline.end_date
            ):
                return False

            return (
                deadline.start_date.date()
                in source_dates
                and
                deadline.end_date.date()
                in source_dates
            )

        # --------------------------------
        # Relative deadline
        # --------------------------------

        if (
            deadline.temporal_kind
            == "relative"
        ):

            expression = (
                deadline.raw_temporal_expression
                or deadline.relative_expression
            )

            if not expression:
                return False

            return self._relative_grounded(
                expression,
                source_text,
            )

        return False