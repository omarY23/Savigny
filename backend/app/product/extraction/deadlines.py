# app/product/extraction/deadlines.py

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider

from app.product.models.deadlines import (
    DeadlineExtraction,
    TenderDeadline,
)

from app.product.normalization.deadlines import (
    normalize_deadline,
)


class DeadlineExtractor:

    def __init__(
        self,
        llm: LLMProvider,
    ):
        self.llm = llm

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[TenderDeadline]:

        prompt = f"""
Extract explicit temporal obligations, dates,
deadlines, validity periods, submission times,
milestones, time windows, and relative timing
requirements.

Classify temporal_kind as:

absolute
    A specific date or date-time.

range
    A start/end period or explicit interval.

relative
    Timing relative to another event.

Rules:

1. Extract only explicit temporal information.

2. Do not invent dates.

3. raw_temporal_expression must preserve the temporal
   expression from the source.

4. source_quote must be a short exact substring copied
   from the source.

5. For relative timing preserve:
   relative_expression
   relative_to

6. Do not calculate relative dates.

7. Do not convert dates yourself. Preserve source text.

If none exist return:

{{"deadlines": []}}

TEXT:

{chunk.text}
"""

        result = self.llm.structured(
            system="""
Extract temporal information from procurement text.

Preserve the original expression.

Do not perform date arithmetic.

Return output exactly matching the supplied schema.
""",
            prompt=prompt,
            schema=DeadlineExtraction,
            strict_schema=True,
        )

        deadlines = []

        for raw in result.deadlines:

            normalized = (
                normalize_deadline(
                    raw,
                    page=chunk.page,
                    block_ids=(
                        chunk.block_ids
                    ),
                )
            )

            if normalized is not None:
                deadlines.append(
                    normalized
                )

        return deadlines