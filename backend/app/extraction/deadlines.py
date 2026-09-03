from app.llm.ollama_client import LocalLLM
from app.models.document import DocumentChunk
from app.models.extraction import DeadlineExtraction
from app.parsing.deadline_normalizer import normalize_deadline


class DeadlineExtractor:

    def __init__(self):
        self.llm = LocalLLM()

    def extract(self, chunk: DocumentChunk):

        prompt = f"""
Extract procurement-relevant deadlines and scheduled
temporal obligations from THIS document chunk.

A result is valid ONLY when the source text explicitly
contains temporal evidence.

Temporal evidence can be:

- an explicit calendar date
- an explicit date and time
- an explicit date range
- a relative deadline tied to another event
- a validity end date
- a scheduled procurement event
- a project milestone with an explicit time constraint

Important rules:

1. Do NOT treat an ordinary requirement as a deadline.

2. Do NOT infer or invent dates.

3. If the source statement contains no explicit temporal
   expression, do NOT extract it.

4. Every extracted item MUST contain
   raw_temporal_expression copied EXACTLY (character for
   character) from the source text. Do not paraphrase,
   translate, or reformat it.

5. Every extracted item MUST contain a short source_quote
   supporting the temporal information.

6. For one absolute date or timestamp:
   temporal_kind = "absolute"

7. For an explicit date range:
   temporal_kind = "range"

8. For a relative deadline:
   temporal_kind = "relative"
   and use relative_expression and relative_to.

9. Do not convert relative deadlines into absolute dates.
   Do not compute or reformat any date. Only copy the
   exact wording found in the source text.

10. Durations that merely describe qualifications,
    experience, retention periods, SLA durations or
    technical characteristics are NOT deadlines.

    However, a duration IS a valid relative deadline when
    it specifies a time limit for completing a scheduled
    project obligation — for example: "muss spätestens
    [duration] nach [Vertragsbeginn/Zuschlag/anderem
    Ereignis] [abgeschlossen/vorgelegt/bereitgestellt]
    sein" or "muss innerhalb von [duration] nach
    [Ereignis] [Handlung ausführen]". These describe WHEN
    something scheduled must happen, not a static
    characteristic — extract them as temporal_kind =
    "relative".

11. Review the complete chunk and extract every valid
    deadline or scheduled temporal obligation.

12. If no valid temporal item exists, return:

{{"deadlines": []}}

13. Every deadline object MUST include ALL of these fields,
    even if some information seems obvious from context:
    title, deadline_type, temporal_kind, raw_temporal_expression,
    source_quote. Never omit a field.

14. Do NOT extract requirements about minimum experience, revenue
    thresholds, insurance coverage amounts, staff counts, reference
    counts, or similar eligibility criteria as deadlines, even if they
    contain numbers — unless that number is explicitly a date or a
    duration governing WHEN something must happen.

TEXT:

{chunk.text}
"""

        result = self.llm.structured(
            system="""
You are a precise temporal information extraction system.

Your purpose is to identify procurement deadlines,
scheduled events, validity dates, date ranges and
relative time-bound project obligations.

Never create temporal information that is not explicitly
supported by the supplied text.

For every result, raw_temporal_expression must contain
the exact temporal wording from the source, copied
verbatim.

A non-temporal requirement must never be converted into
a deadline.

Return only objects that are directly supported by
temporal evidence in the source text.
""",
            prompt=prompt,
            schema=DeadlineExtraction,
        )

        deadlines = []

        for raw in result.deadlines:
            normalized = normalize_deadline(
                raw,
                chunk.text,
                chunk.page,
            )
            if normalized is not None:
                deadlines.append(normalized)

        return deadlines