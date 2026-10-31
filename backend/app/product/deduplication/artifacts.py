# app/product/deduplication/artifacts.py

"""
Artifact deduplication.

Matching priority:

1. Artifact identifier (e.g. a form number), when present.
2. An artifact without identifier merges into the single
   identified artifact of the same name and type. If the
   name is shared by several identified artifacts, the
   mention is ambiguous and stays separate.
3. Otherwise: same folded name and artifact type.

No semantic/fuzzy matching. When mentions merge, every
source is preserved and the stricter obligation wins:
required > conditional > optional, and the earliest
delivery stage applies.
"""

from app.product.grounding import (
    fold,
    normalize_identifier,
)
from app.product.models.artifacts import (
    RequiredArtifact,
)
from app.product.models.sources import (
    merge_sources,
)


_REQUIREMENT_STRENGTH = {
    "required": 0,
    "conditional": 1,
    "optional": 2,
}

_STAGE_ORDER = {
    "bid_submission": 0,
    "conditional_bid_submission": 1,
    "on_request": 2,
    "post_award": 3,
    "unspecified": 4,
}


def _name_key(
    artifact: RequiredArtifact,
) -> tuple:

    return (
        fold(artifact.name),
        ("template" if artifact.artifact_type in {"form", "questionnaire", "price_schedule"}
         else artifact.artifact_type),
    )


class ArtifactDeduplicator:

    @staticmethod
    def _merge(
        target: RequiredArtifact,
        incoming: RequiredArtifact,
    ) -> None:
        target.fields_required = list(dict.fromkeys(target.fields_required + incoming.fields_required))
        target.review_note = " ".join(dict.fromkeys(note for note in
                                                    (target.review_note, incoming.review_note) if note))

        target.signature_required = target.signature_required or incoming.signature_required
        target.signature_sources = merge_sources(target.signature_sources, incoming.signature_sources)
        target.decision_sources = merge_sources(target.decision_sources, incoming.decision_sources)
        if target.alternative_group is None:
            target.alternative_group = incoming.alternative_group
            target.alternative_quote = incoming.alternative_quote

        target.sources = merge_sources(
            target.sources,
            incoming.sources,
        )

        known_quotes = {
            fold(quote)
            for quote in target.source_quotes
        }

        for quote in incoming.source_quotes:

            if fold(quote) not in known_quotes:
                known_quotes.add(
                    fold(quote)
                )
                target.source_quotes.append(
                    quote
                )

        for block_id in incoming.block_ids:

            if block_id not in target.block_ids:
                target.block_ids.append(
                    block_id
                )

        if (
            _REQUIREMENT_STRENGTH[
                incoming.requirement_type
            ]
            < _REQUIREMENT_STRENGTH[
                target.requirement_type
            ]
        ):
            target.requirement_type = (
                incoming.requirement_type
            )

        if target.requirement_type == "conditional":

            if (
                not target.condition
                and incoming.condition
            ):
                target.condition = (
                    incoming.condition
                )

        else:
            target.condition = None

        if (
            _STAGE_ORDER[
                incoming.delivery_stage
            ]
            < _STAGE_ORDER[
                target.delivery_stage
            ]
        ):
            target.delivery_stage = (
                incoming.delivery_stage
            )

        if (
            not target.artifact_id
            and incoming.artifact_id
        ):
            target.artifact_id = (
                incoming.artifact_id
            )

        if (
            not target.source_requirement_id
            and incoming.source_requirement_id
        ):
            target.source_requirement_id = (
                incoming
                .source_requirement_id
            )

    def deduplicate(
        self,
        artifacts: list[RequiredArtifact],
    ) -> list[RequiredArtifact]:
        """
        Merge duplicates, keeping first-occurrence order.

        Inputs are not mutated.
        """

        merged: list[
            RequiredArtifact
        ] = []

        by_id: dict[
            str,
            RequiredArtifact,
        ] = {}

        # Pass 1: identified artifacts.
        for artifact in artifacts:

            key = normalize_identifier(
                artifact.artifact_id
            )

            if key is None:
                continue

            if key in by_id:
                self._merge(
                    by_id[key],
                    artifact,
                )
                continue

            copy = artifact.model_copy(
                deep=True
            )

            by_id[key] = copy

            merged.append(copy)

        # Names shared by exactly one identified artifact.
        identified_by_name: dict[
            tuple,
            list[RequiredArtifact],
        ] = {}

        for artifact in by_id.values():

            identified_by_name.setdefault(
                _name_key(artifact),
                [],
            ).append(artifact)

        # Pass 2: artifacts without identifier.
        by_name: dict[
            tuple,
            RequiredArtifact,
        ] = {}

        for artifact in artifacts:

            if normalize_identifier(
                artifact.artifact_id
            ):
                continue

            key = _name_key(artifact)

            owners = identified_by_name.get(
                key,
                [],
            )

            if len(owners) == 1:
                self._merge(
                    owners[0],
                    artifact,
                )
                continue

            if key in by_name:
                self._merge(
                    by_name[key],
                    artifact,
                )
                continue

            copy = artifact.model_copy(
                deep=True
            )

            by_name[key] = copy

            merged.append(copy)

        order = {
            id(item): position
            for position, item in enumerate(
                merged
            )
        }

        # Restore document order of first appearance.
        first_seen: dict[int, int] = {}

        for position, artifact in enumerate(
            artifacts
        ):

            key = normalize_identifier(
                artifact.artifact_id
            )

            if key is not None:
                target = by_id[key]

            else:
                owners = identified_by_name.get(
                    _name_key(artifact),
                    [],
                )

                target = (
                    owners[0]
                    if len(owners) == 1
                    else by_name[
                        _name_key(artifact)
                    ]
                )

            first_seen.setdefault(
                id(target),
                position,
            )

        return sorted(
            merged,
            key=lambda item: first_seen.get(
                id(item),
                order[id(item)],
            ),
        )
