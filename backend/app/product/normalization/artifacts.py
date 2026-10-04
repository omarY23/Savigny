# app/product/normalization/artifacts.py

from app.documents.models import (
    DocumentChunk,
)

from app.product.models.artifacts import (
    RawArtifact,
    RequiredArtifact,
)


def _normalize_whitespace(
    value: str,
) -> str:

    return " ".join(
        value.strip().split()
    )


def _find_casefold(
    value: str,
    source: str,
) -> tuple[int, int] | None:

    value_folded = (
        value.casefold()
    )

    source_folded = (
        source.casefold()
    )

    start = (
        source_folded.find(
            value_folded
        )
    )

    if start < 0:
        return None

    return (
        start,
        start + len(value),
    )


def _local_context(
    source: str,
    start: int,
    end: int,
) -> str:

    left_newline = (
        source.rfind(
            "\n",
            0,
            start,
        )
    )

    left_period = (
        source.rfind(
            ".",
            0,
            start,
        )
    )

    left = max(
        left_newline,
        left_period,
    )

    if left < 0:
        left = 0
    else:
        left += 1

    right_candidates = []

    newline = source.find(
        "\n",
        end,
    )

    period = source.find(
        ".",
        end,
    )

    if newline >= 0:
        right_candidates.append(
            newline
        )

    if period >= 0:
        right_candidates.append(
            period + 1
        )

    if right_candidates:

        right = min(
            right_candidates
        )

    else:

        right = len(
            source
        )

    return (
        _normalize_whitespace(
            source[left:right]
        )
    )


def _grounded(
    value: str | None,
    evidence: str,
) -> bool:

    if not value:
        return True

    return (
        value.casefold()
        in evidence.casefold()
    )


def normalize_artifact(
    raw: RawArtifact,
    *,
    chunk: DocumentChunk,
) -> RequiredArtifact | None:

    anchor = (
        raw.evidence_anchor
        or ""
    ).strip()

    if not anchor:
        return None

    span = _find_casefold(
        anchor,
        chunk.text,
    )

    if span is None:
        return None

    quote = _local_context(
        chunk.text,
        span[0],
        span[1],
    )

    if not quote:
        return None

    name = (
        raw.name
        or ""
    ).strip()

    if not name:
        return None

    artifact_id = (
        raw.artifact_id.strip()
        if raw.artifact_id
        else None
    )

    source_requirement_id = (
        raw
        .source_requirement_id
        .strip()
        if raw.source_requirement_id
        else None
    )

    if not _grounded(
        artifact_id,
        quote,
    ):
        artifact_id = None

    if not _grounded(
        source_requirement_id,
        quote,
    ):
        source_requirement_id = None

    condition = (
        raw.condition.strip()
        if raw.condition
        else None
    )

    if (
        raw.requirement_type
        != "conditional"
    ):
        condition = None

    return RequiredArtifact(
        artifact_id=artifact_id,
        source_requirement_id=(
            source_requirement_id
        ),
        name=name,
        artifact_type=(
            raw.artifact_type
        ),
        delivery_stage=(
            raw.delivery_stage
        ),
        requirement_type=(
            raw.requirement_type
        ),
        condition=condition,
        source_quotes=[
            quote
        ],
        page=chunk.page,
        block_ids=(
            chunk.block_ids
        ),
        parsed_ok=True,
    )