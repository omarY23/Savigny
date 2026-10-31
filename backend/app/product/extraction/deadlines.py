# app/product/extraction/deadlines.py

from app.documents.models import (
    DocumentChunk,
)
from app.llm.base import LLMProvider

from app.product.grounding import (
    context_quote,
    ground,
)
from app.product.models.deadlines import (
    DeadlineExtraction,
    TenderDeadline,
)
from app.product.normalization.deadlines import (
    normalize_deadline,
)
from app.product.normalization.temporal import (
    TemporalParser,
)


SYSTEM_PROMPT = """
You identify temporal obligations in procurement text.

Copy temporal expressions verbatim from the source. Never
convert, translate, reformat or calculate dates.

Return output exactly matching the supplied schema.
"""


PROMPT_TEMPLATE = """
Identify every explicit date, deadline, time limit,
validity period, time window and relative timing rule in
the source text.

For each one return:

title
    Short label for what the date or time limit is about,
    in the language of the source.

deadline_type
    submission              bids/offers must be received
    clarification_request   last moment to ask questions
    clarification_response  answers to questions are given
    publication             publication of the procedure
    bid_validity            bids remain binding until
    presentation            presentation / demonstration
    site_visit              site visit / inspection
    award                   award decision
    contract_start          contract or service begins
    contract_end            contract or service ends
    delivery                something must be delivered
    milestone               project milestone
    reporting               reports must be provided
    notification            something must be notified
    service_level           response / resolution times
    other                   anything else

temporal_kind
    absolute   one specific date, optionally with a time
    range      a start and an end (period or window)
    relative   measured from another event, e.g. a number
               of days after award

raw_temporal_expression
    The temporal expression copied character for character
    from the source: only the date, date and time, period,
    or relative phrase. Include an adjacent time zone.

relative_to
    For relative deadlines: the event the time is measured
    from, as stated in the source. Otherwise null.

offset_value, offset_unit, offset_direction
    For relative deadlines: the amount, its unit and
    whether the deadline lies before or after the event.
    Otherwise null.

source_quote
    The complete sentence or table row containing the
    expression, copied character for character.

Rules:

1. Extract only temporal information that is explicitly
   present. Never invent dates.
2. Copy text exactly as written. Do not normalize dates,
   numbers, spelling or punctuation.
3. Do not perform date arithmetic.
4. If the same date is stated in several places in this
   text, return each statement separately.
5. Durations that only describe a qualification (for
   example required years of experience or the age of a
   reference project) are not deadlines.
6. Headings and table captions alone are not deadlines.
7. Classify the event, not the verb: submitting a project deliverable after
   award is delivery/milestone, not submission. Bid validity applies only to
   the offer remaining binding, never retention/deletion of operational data.
8. An age limit on evidence is a document-validity constraint (other), not
   a bid submission deadline. Include the age constraint's reference event.

If none exist return:

{{"deadlines": []}}

TEXT:

{text}
"""


class DeadlineExtractor:

    def __init__(
        self,
        llm: LLMProvider,
        *,
        temporal_parser: TemporalParser | None = None,
    ):
        """
        temporal_parser:
            Optional configured parser, e.g. with month
            names for the tender's language. The default
            recognises numeric and ISO dates.
        """

        self.llm = llm

        self.temporal_parser = (
            temporal_parser
            or TemporalParser()
        )

    def extract(
        self,
        chunk: DocumentChunk,
    ) -> list[TenderDeadline]:

        if not chunk.text.strip():
            return []

        result = self.llm.structured(
            system=SYSTEM_PROMPT,
            prompt=PROMPT_TEMPLATE.format(
                text=chunk.text,
            ),
            schema=DeadlineExtraction,
            strict_schema=True,
        )

        deadlines: list[
            TenderDeadline
        ] = []

        for raw in result.deadlines:

            deadline = self._ground_and_normalize(
                raw,
                chunk,
            )

            if deadline is not None:
                deadlines.append(
                    deadline
                )

        return deadlines

    def _ground_and_normalize(
        self,
        raw,
        chunk: DocumentChunk,
    ) -> TenderDeadline | None:

        expression_text = (
            raw.raw_temporal_expression
            or ""
        ).strip()

        if not expression_text:
            return None

        quote = ground(
            raw.source_quote,
            chunk,
        )

        # Prefer the occurrence of the expression inside
        # the quoted statement: the same date may appear
        # elsewhere in the chunk.
        expression = (
            ground(
                expression_text,
                chunk,
                within=quote.span,
            )
            if quote is not None
            else None
        )

        if expression is None:

            expression = ground(
                expression_text,
                chunk,
            )

            if expression is None:
                # The temporal expression is not in the
                # source: the model reformatted or
                # invented it. Never parse model text.
                return None

            quote = context_quote(
                chunk,
                expression.span,
            )

        return normalize_deadline(
            raw,
            expression=expression.text,
            source=quote.source,
            parser=self.temporal_parser,
        )
