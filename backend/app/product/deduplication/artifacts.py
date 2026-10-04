# app/product/deduplication/artifacts.py

from app.product.models.artifacts import (
    RequiredArtifact,
)


class ArtifactDeduplicator:

    @staticmethod
    def _normalize(
        value: str | None,
    ) -> str:

        if not value:
            return ""

        return " ".join(
            value.casefold().split()
        )

    def _key(
        self,
        artifact: RequiredArtifact,
    ) -> tuple:

        if artifact.artifact_id:

            return (
                "id",
                self._normalize(
                    artifact.artifact_id
                ),
            )

        return (
            "artifact",
            artifact.artifact_type,
            self._normalize(
                artifact.name
            ),
            artifact.delivery_stage,
        )

    def deduplicate(
        self,
        artifacts: list[
            RequiredArtifact
        ],
    ) -> list[RequiredArtifact]:

        merged: dict[
            tuple,
            RequiredArtifact,
        ] = {}

        for artifact in artifacts:

            key = self._key(
                artifact
            )

            if key not in merged:

                merged[key] = (
                    artifact
                )

                continue

            existing = merged[
                key
            ]

            for quote in (
                artifact.source_quotes
            ):

                if (
                    quote
                    not in
                    existing.source_quotes
                ):

                    existing.source_quotes.append(
                        quote
                    )

            for block_id in (
                artifact.block_ids
            ):

                if (
                    block_id
                    not in
                    existing.block_ids
                ):

                    existing.block_ids.append(
                        block_id
                    )

            if (
                artifact.condition
                and not
                existing.condition
            ):

                existing.condition = (
                    artifact.condition
                )

            if (
                artifact.source_requirement_id
                and not
                existing.source_requirement_id
            ):

                existing.source_requirement_id = (
                    artifact
                    .source_requirement_id
                )

        return list(
            merged.values()
        )