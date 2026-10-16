# app/product/models/sources.py

from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    """
    Provenance of one extracted item.

    quote is an exact span copied from the source
    document. page and block_ids identify where that
    span is located, resolved from the quote itself
    rather than from the surrounding chunk.
    """

    document_id: str | None = None

    page: int | None = None

    block_ids: list[str] = Field(
        default_factory=list
    )

    quote: str


def merge_sources(
    existing: list[SourceReference],
    incoming: list[SourceReference],
) -> list[SourceReference]:
    """
    Append incoming sources that are not already
    present. Order is preserved: first occurrence wins.

    Two sources are identical when they point to the same
    document, page and (whitespace/case-normalized) quote.
    """

    def key(
        source: SourceReference,
    ) -> tuple:

        return (
            source.document_id,
            source.page,
            " ".join(
                source.quote.casefold().split()
            ),
        )

    seen = {
        key(source)
        for source in existing
    }

    merged = list(existing)

    for source in incoming:

        source_key = key(source)

        if source_key in seen:
            continue

        seen.add(source_key)

        merged.append(source)

    return merged
