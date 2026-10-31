# app/product/deduplication/requirements.py

"""
Requirement deduplication.

Duplicates arise from overlapping chunks, from the same
clause being restated in several sections (summary table
and detailed clause), and from a model returning the same
item twice.

Matching priority (no semantic/fuzzy matching):

1. Explicit requirement identifier. Identifiers are
   unique within a tender, so equal ids are the same
   requirement and different ids are never merged.

2. Grounded source quote. Two requirements anchored on the
   same source statement are merged when they also agree:
   same requirement type and category, and the same title
   or description (or one description contained in the
   other). This guard keeps apart distinct obligations
   that a model deliberately split out of one sentence.

3. Normalized description, within the same category.

Merging never discards provenance: all sources are kept,
conditions are united, and the stricter obligation wins
(required > conditional > optional). A requirement without
an id adopts the id of the requirement it is merged with.
A match by quote or description must be unambiguous; if
several existing requirements qualify, nothing is merged.
"""

from dataclasses import dataclass, field

from app.product.grounding import (
    fold,
    normalize_identifier,
)
from app.product.models.requirements import (
    Requirement,
    RequirementCondition,
    RequirementType,
)
from app.product.models.sources import (
    merge_sources,
)


_STRENGTH = {
    RequirementType.REQUIRED: 0,
    RequirementType.CONDITIONAL: 1,
    RequirementType.OPTIONAL: 2,
}


@dataclass
class _Entry:
    requirement: Requirement

    id_key: str | None = None

    quote_keys: set[str] = field(
        default_factory=set
    )

    title_key: str = ""

    description_key: str = ""

    def refresh(
        self,
    ) -> None:

        requirement = self.requirement

        self.id_key = normalize_identifier(
            requirement.requirement_id
        )

        self.quote_keys = {
            fold(source.quote)
            for source in requirement.sources
            if source.quote.strip()
        }

        self.title_key = fold(
            requirement.title
        )

        self.description_key = fold(
            requirement.description
        )


def _condition_key(
    condition: RequirementCondition,
) -> tuple:

    return (
        fold(condition.label),
        condition.operator,
        fold(condition.expected_value),
        condition.check_type,
        condition.field_name,
    )


class RequirementDeduplicator:

    # -----------------------------------------------------
    # Matching
    # -----------------------------------------------------

    @staticmethod
    def _agree(
        entry: _Entry,
        candidate: _Entry,
    ) -> bool:

        first = entry.requirement
        second = candidate.requirement

        if (
            first.requirement_type
            != second.requirement_type
            or first.category
            != second.category
        ):
            return False

        if entry.title_key == candidate.title_key:
            return True

        first_description = entry.description_key
        second_description = (
            candidate.description_key
        )

        if not (
            first_description
            and second_description
        ):
            return False

        return (
            first_description
            in second_description
            or second_description
            in first_description
        )

    @staticmethod
    def _ids_compatible(
        entry: _Entry,
        candidate: _Entry,
    ) -> bool:

        return (
            entry.id_key is None
            or candidate.id_key is None
            or entry.id_key == candidate.id_key
        )

    def _find_match(
        self,
        entries: list[_Entry],
        candidate: _Entry,
    ) -> _Entry | None:

        # 1. Identifier
        if candidate.id_key is not None:

            for entry in entries:

                if entry.id_key == candidate.id_key:
                    return entry

        compatible = [
            entry
            for entry in entries
            if self._ids_compatible(
                entry,
                candidate,
            )
        ]

        # 2. Grounded source quote
        by_quote = [
            entry
            for entry in compatible
            if entry.quote_keys
            & candidate.quote_keys
            and self._agree(
                entry,
                candidate,
            )
        ]

        if len(by_quote) == 1:
            return by_quote[0]

        if len(by_quote) > 1:
            return None

        # 3. Normalized description
        if not candidate.description_key:
            return None

        by_description = [
            entry
            for entry in compatible
            if entry.description_key
            == candidate.description_key
            and entry.requirement.category
            == candidate.requirement.category
        ]

        if len(by_description) == 1:
            return by_description[0]

        return None

    # -----------------------------------------------------
    # Merging
    # -----------------------------------------------------

    @staticmethod
    def _merge(
        target: Requirement,
        incoming: Requirement,
    ) -> None:

        target.sources = merge_sources(
            target.sources,
            incoming.sources,
        )

        if target.scope == "unspecified":
            target.scope = incoming.scope

        if (
            not target.requirement_id
            and incoming.requirement_id
        ):
            target.requirement_id = (
                incoming.requirement_id
            )

        if (
            _STRENGTH[incoming.requirement_type]
            < _STRENGTH[target.requirement_type]
        ):
            target.requirement_type = (
                incoming.requirement_type
            )

        if (
            target.condition is None
            and incoming.condition is not None
        ):
            target.condition = (
                incoming.condition
            )

        if (
            not target.required_document
            and incoming.required_document
        ):
            target.required_document = (
                incoming.required_document
            )

        known = {
            _condition_key(condition)
            for condition in target.conditions
        }

        for condition in incoming.conditions:

            key = _condition_key(condition)

            if key not in known:
                known.add(key)
                target.conditions.append(
                    condition
                )

    # -----------------------------------------------------
    # Public API
    # -----------------------------------------------------

    def deduplicate(
        self,
        requirements: list[Requirement],
    ) -> list[Requirement]:
        """
        Merge duplicates, keeping first-occurrence order.

        Inputs are not mutated.
        """

        entries: list[_Entry] = []

        for requirement in requirements:

            candidate = _Entry(
                requirement=requirement
            )

            candidate.refresh()

            match = self._find_match(
                entries,
                candidate,
            )

            if match is None:

                copy = _Entry(
                    requirement=(
                        requirement.model_copy(
                            deep=True
                        )
                    )
                )

                copy.refresh()

                entries.append(copy)

                continue

            self._merge(
                match.requirement,
                requirement.model_copy(
                    deep=True
                ),
            )

            match.refresh()

        return [
            entry.requirement
            for entry in entries
        ]
