# app/product/normalization/artifacts.py

"""
Deterministic normalization of reviewed artifact
candidates.

Every artifact must be grounded: its evidence anchor has
to occur in the source chunk. The evidence quote is the
enclosing sentence (or table row) of the anchor, taken
from the source, with exact page/block provenance.

Identifiers are only kept when the evidence states them.
"""

from app.documents.models import (
    DocumentChunk,
)

from app.product.grounding import (
    ground,
    ground_with_context,
    identifier_in_text,
    normalize_identifier,
)
from app.product.models.artifacts import (
    RawArtifact,
    RequiredArtifact,
)


def _clean(
    value: str | None,
) -> str | None:

    if value is None:
        return None

    value = " ".join(
        value.split()
    )

    return value or None


def source_name(
    name: str | None,
    chunk: DocumentChunk,
) -> str | None:
    """
    The artifact name as written in the source when the
    model's name occurs there; otherwise the cleaned model
    name. Prevents silent re-casing/re-spelling of names
    that are present verbatim.
    """

    name = _clean(name)

    if not name:
        return None

    grounded = ground(
        name,
        chunk,
    )

    if grounded is None:
        return name

    text = chunk.text
    start = grounded.span.start
    end = grounded.span.end

    # Only adopt the source spelling for a whole-word
    # match ("Plan" must not resolve inside "Projektplan").
    if (
        (start > 0 and text[start - 1].isalnum())
        or (end < len(text) and text[end].isalnum())
    ):
        return name

    return " ".join(
        grounded.text.split()
    )


def normalize_artifact(
    raw: RawArtifact,
    *,
    chunk: DocumentChunk,
) -> RequiredArtifact | None:

    evidence = ground_with_context(
        raw.evidence_anchor,
        chunk,
    )

    if evidence is None:
        return None

    name = source_name(
        raw.name,
        chunk,
    )

    if not name:
        return None

    artifact_id = _clean(
        raw.artifact_id
    )

    source_requirement_id = _clean(
        raw.source_requirement_id
    )

    identity = ground(raw.identity_anchor, chunk)
    identity_text = identity.text if identity else evidence.text
    if not identifier_in_text(
        artifact_id,
        identity_text,
    ):
        artifact_id = None

    if not identifier_in_text(
        source_requirement_id,
        evidence.text,
    ):
        source_requirement_id = None

    # A requirement / clause number is not an artifact id.
    if (
        artifact_id
        and normalize_identifier(artifact_id)
        == normalize_identifier(
            source_requirement_id
        )
    ):
        artifact_id = None

    condition = (
        _clean(raw.condition)
        if raw.requirement_type == "conditional"
        else None
    )

    signature = ground(raw.signature_anchor, chunk, within=evidence.span)
    return RequiredArtifact(
        signature_required=bool(signature),
        signature_sources=[signature.source] if signature else [],
        artifact_id=artifact_id,
        source_requirement_id=(
            source_requirement_id
        ),
        name=name,
        artifact_type=raw.artifact_type,
        delivery_stage=raw.delivery_stage,
        requirement_type=(
            raw.requirement_type
        ),
        condition=condition,
        source_quotes=[
            evidence.text
        ],
        page=evidence.source.page,
        block_ids=list(
            evidence.source.block_ids
        ),
        sources=[
            evidence.source
        ],
        parsed_ok=True,
    )
