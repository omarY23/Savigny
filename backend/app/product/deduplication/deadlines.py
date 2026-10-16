# app/product/deduplication/deadlines.py

"""
Deadline deduplication.

Tenders state the same deadline several times (summary
table, timeline section, the clause itself). Mentions are
merged when they denote the same moment, and every source
of the merged mentions is preserved.

Rules (deterministic, conservative):

- Type and temporal kind must match.
- Parsed absolute/range deadlines match on their calendar
  values. A mention without a time of day matches the same
  day stated with a time; the more precise value is kept.
  Different times never match.
- Procedure-level events (submission deadline, award, ...)
  occur once per procedure, so the same type and date is
  the same event. Per-item types (deliveries, milestones,
  reports, ...) additionally need the same title or a
  shared source statement, so two different deliverables
  due on the same day stay separate.
- Relative deadlines match on their structured offset and
  reference event, or on identical source expressions.
- Unparsed deadlines only match on an identical source
  expression. They never share a key with "no date".
"""

from datetime import datetime

from app.product.grounding import (
    fold,
)
from app.product.models.deadlines import (
    TenderDeadline,
)
from app.product.models.sources import (
    merge_sources,
)


PROCEDURE_EVENTS = frozenset(
    {
        "submission",
        "clarification_request",
        "clarification_response",
        "publication",
        "bid_validity",
        "presentation",
        "site_visit",
        "award",
        "contract_start",
        "contract_end",
    }
)


def _same_moment(
    first: datetime | None,
    first_has_time: bool,
    second: datetime | None,
    second_has_time: bool,
) -> bool:

    if first is None or second is None:
        return False

    if first.date() != second.date():
        return False

    if first_has_time and second_has_time:
        return first.time() == second.time()

    return True


def _compatible_timezones(
    first: TenderDeadline,
    second: TenderDeadline,
) -> bool:

    if not first.timezone or not second.timezone:
        return True

    return (
        fold(first.timezone)
        == fold(second.timezone)
    )


class DeadlineDeduplicator:

    # -----------------------------------------------------
    # Matching
    # -----------------------------------------------------

    def _same_value(
        self,
        first: TenderDeadline,
        second: TenderDeadline,
    ) -> bool:

        if not (
            first.parsed_ok
            and second.parsed_ok
        ):
            return (
                fold(
                    first.raw_temporal_expression
                )
                == fold(
                    second.raw_temporal_expression
                )
            )

        if first.temporal_kind == "absolute":

            return (
                _same_moment(
                    first.date,
                    first.has_time,
                    second.date,
                    second.has_time,
                )
                and _compatible_timezones(
                    first,
                    second,
                )
            )

        if first.temporal_kind == "range":

            return (
                _same_moment(
                    first.start_date,
                    first.has_time,
                    second.start_date,
                    second.has_time,
                )
                and _same_moment(
                    first.end_date,
                    first.end_has_time,
                    second.end_date,
                    second.end_has_time,
                )
                and _compatible_timezones(
                    first,
                    second,
                )
            )

        # Relative
        if (
            first.offset_value is not None
            and second.offset_value is not None
        ):
            return (
                first.offset_value
                == second.offset_value
                and first.offset_unit
                == second.offset_unit
                and first.offset_direction
                == second.offset_direction
                and fold(
                    first.relative_to or ""
                )
                == fold(
                    second.relative_to or ""
                )
            )

        return (
            fold(
                first.raw_temporal_expression
            )
            == fold(
                second.raw_temporal_expression
            )
            and fold(
                first.relative_to or ""
            )
            == fold(
                second.relative_to or ""
            )
        )

    @staticmethod
    def _same_subject(
        first: TenderDeadline,
        second: TenderDeadline,
    ) -> bool:

        if (
            first.deadline_type
            in PROCEDURE_EVENTS
        ):
            return True

        if fold(first.title) == fold(
            second.title
        ):
            return True

        first_quotes = {
            fold(source.quote)
            for source in first.sources
        }

        return any(
            fold(source.quote)
            in first_quotes
            for source in second.sources
        )

    def is_duplicate(
        self,
        first: TenderDeadline,
        second: TenderDeadline,
    ) -> bool:

        return (
            first.deadline_type
            == second.deadline_type
            and first.temporal_kind
            == second.temporal_kind
            and self._same_value(
                first,
                second,
            )
            and self._same_subject(
                first,
                second,
            )
        )

    # -----------------------------------------------------
    # Merging
    # -----------------------------------------------------

    @staticmethod
    def _merge(
        target: TenderDeadline,
        incoming: TenderDeadline,
    ) -> None:

        target.sources = merge_sources(
            target.sources,
            incoming.sources,
        )

        for block_id in incoming.block_ids:

            if block_id not in target.block_ids:
                target.block_ids.append(
                    block_id
                )

        # Keep the most precise statement of the moment.
        if (
            incoming.has_time
            and not target.has_time
        ):

            if target.temporal_kind == "absolute":
                target.date = incoming.date

            else:
                target.start_date = (
                    incoming.start_date
                )

            target.has_time = True

        if (
            incoming.end_has_time
            and not target.end_has_time
        ):
            target.end_date = incoming.end_date
            target.end_has_time = True

        if (
            incoming.timezone
            and not target.timezone
        ):
            target.timezone = incoming.timezone

        if (
            target.relative_to is None
            and incoming.relative_to
        ):
            target.relative_to = (
                incoming.relative_to
            )

    # -----------------------------------------------------
    # Public API
    # -----------------------------------------------------

    def deduplicate(
        self,
        deadlines: list[TenderDeadline],
    ) -> list[TenderDeadline]:
        """
        Merge duplicates, keeping first-occurrence order.

        Inputs are not mutated.
        """

        merged: list[
            TenderDeadline
        ] = []

        for deadline in deadlines:

            for existing in merged:

                if self.is_duplicate(
                    existing,
                    deadline,
                ):
                    self._merge(
                        existing,
                        deadline,
                    )
                    break

            else:
                merged.append(
                    deadline.model_copy(
                        deep=True
                    )
                )

        return merged
