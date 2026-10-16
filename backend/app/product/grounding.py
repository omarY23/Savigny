# app/product/grounding.py

"""
Source grounding shared by all product extractors.

LLM output is only trusted when it can be located in the
source text. This module finds a model-supplied quote in a
chunk and resolves it to:

- the exact original text (never the model's copy),
- its character span inside the chunk,
- the page and block ids that the span actually covers.

Matching is tolerant to differences that carry no meaning:
letter case, runs of whitespace / line breaks, Unicode
compatibility forms, typographic quotes and dashes, soft
hyphens and words hyphenated across a line break. It is not
fuzzy: every non-whitespace character must still match.

Offsets are tracked per original character, so case folding
that changes length (e.g. "ß" -> "ss") can never shift the
resolved span.
"""

import re
import unicodedata
from dataclasses import dataclass

from app.documents.models import (
    DocumentChunk,
)
from app.product.models.sources import (
    SourceReference,
)


_EQUIVALENT = {
    "‘": "'",
    "’": "'",
    "‚": "'",
    "‛": "'",
    "′": "'",
    "“": '"',
    "”": '"',
    "„": '"',
    "‟": '"',
    "«": '"',
    "»": '"',
    "″": '"',
    "‐": "-",
    "‑": "-",
    "‒": "-",
    "–": "-",
    "—": "-",
    "−": "-",
}

_IGNORED = frozenset(
    {
        "­",  # soft hyphen
        "​",  # zero-width space
        "‌",
        "‍",
        "﻿",
    }
)

_HYPHENS = frozenset(
    {
        "-",
        "‐",
        "‑",
    }
)

_SENTENCE_END = frozenset(".!?")

# Sentence terminators of scripts without letter case.
_UNCASED_SENTENCE_END = frozenset(
    "。！？"
)


@dataclass(frozen=True)
class TextSpan:
    start: int

    end: int

    def contains(
        self,
        other: "TextSpan",
    ) -> bool:

        return (
            self.start <= other.start
            and other.end <= self.end
        )


@dataclass(frozen=True)
class GroundedQuote:
    """
    A model quote located in a chunk.

    text is the exact original source text of the span.
    """

    text: str

    span: TextSpan

    source: SourceReference


# =========================================================
# Folding
# =========================================================


def _fold_char(
    char: str,
) -> str:

    if char in _IGNORED:
        return ""

    char = _EQUIVALENT.get(
        char,
        char,
    )

    return unicodedata.normalize(
        "NFKC",
        char,
    ).casefold()


class FoldedText:
    """
    Comparison form of a text with a map back to the
    original character offsets.

    join_hyphenation removes a hyphen followed by a line
    break and a lowercase letter ("Ange-\\nbot" ->
    "angebot"), recovering words split by PDF layout.
    """

    def __init__(
        self,
        text: str,
        *,
        join_hyphenation: bool = False,
    ):

        chars: list[str] = []
        index_map: list[int] = []

        pending_space: int | None = None

        position = 0
        length = len(text)

        while position < length:

            char = text[position]

            if (
                join_hyphenation
                and char in _HYPHENS
            ):

                look = position + 1
                saw_newline = False

                while (
                    look < length
                    and text[look].isspace()
                ):
                    saw_newline = (
                        saw_newline
                        or text[look] in "\r\n"
                    )
                    look += 1

                if (
                    saw_newline
                    and look < length
                    and text[look].islower()
                    and chars
                    and chars[-1].isalpha()
                ):
                    position = look
                    continue

            if char.isspace():

                if (
                    chars
                    and pending_space is None
                ):
                    pending_space = position

                position += 1
                continue

            folded = _fold_char(
                char
            )

            if folded:

                if pending_space is not None:
                    chars.append(" ")
                    index_map.append(
                        pending_space
                    )
                    pending_space = None

                for piece in folded:

                    if piece.isspace():
                        piece = " "

                    chars.append(piece)
                    index_map.append(
                        position
                    )

            position += 1

        self.text = "".join(chars)

        self.index_map = index_map

    def original_span(
        self,
        start: int,
        end: int,
    ) -> TextSpan:
        """
        Map a [start, end) range of folded text back to the
        original text.
        """

        return TextSpan(
            start=self.index_map[start],
            end=(
                self.index_map[end - 1]
                + 1
            ),
        )

    def folded_offset(
        self,
        original_offset: int,
    ) -> int:
        """
        First folded position at or after an original
        offset.
        """

        for index, value in enumerate(
            self.index_map
        ):

            if value >= original_offset:
                return index

        return len(
            self.index_map
        )


def fold(
    text: str,
) -> str:
    """
    Comparison key for short strings (titles, names,
    identifiers): case-, whitespace- and Unicode-form
    insensitive.
    """

    return FoldedText(
        text or ""
    ).text


# =========================================================
# Locating
# =========================================================


def locate(
    needle: str,
    haystack: str,
    *,
    within: TextSpan | None = None,
) -> TextSpan | None:
    """
    Find needle in haystack and return the original span.

    Exact folded matching is tried first; matching that
    additionally joins line-break hyphenation is the
    fallback. Returns the first occurrence (inside `within`
    when given), or None.
    """

    if not needle or not needle.strip():
        return None

    for join in (
        False,
        True,
    ):

        folded_needle = FoldedText(
            needle,
            join_hyphenation=join,
        ).text

        if not folded_needle:
            return None

        folded_haystack = FoldedText(
            haystack,
            join_hyphenation=join,
        )

        lower = 0
        upper = len(
            folded_haystack.text
        )

        if within is not None:

            lower = (
                folded_haystack.folded_offset(
                    within.start
                )
            )

            upper = (
                folded_haystack.folded_offset(
                    within.end
                )
            )

        index = folded_haystack.text.find(
            folded_needle,
            lower,
            upper,
        )

        if index < 0:
            continue

        return folded_haystack.original_span(
            index,
            index + len(folded_needle),
        )

    return None


def contains(
    needle: str,
    haystack: str,
) -> bool:

    return (
        locate(
            needle,
            haystack,
        )
        is not None
    )


# =========================================================
# Identifiers
# =========================================================


_ID_PARTS = re.compile(
    r"^(.*?)(\d+)$"
)

# Largest identifier range accepted as an implicit list.
_MAX_ID_RANGE = 500


def normalize_identifier(
    identifier: str | None,
) -> str | None:
    """
    Comparison key for identifiers: folded, inner
    whitespace removed ("F 01" == "f01").
    """

    if not identifier:
        return None

    key = "".join(
        fold(identifier).split()
    )

    return key or None


def identifier_in_text(
    identifier: str | None,
    text: str,
) -> bool:
    """
    True when the identifier occurs in text as a whole
    token ("F1" is not found inside "F10"), or falls inside
    an explicit dash range of the same series
    ("F03" in "F01-F07" or "F01 – F07").

    Ranges joined by words ("F01 to F07") are deliberately
    not expanded: connecting words are language-specific
    and indistinguishable from lists ("F01 and F07").
    """

    folded_id = normalize_identifier(
        identifier
    )

    if folded_id is None:
        return False

    folded_text = fold(text)

    # Whitespace inside identifiers is not significant
    # ("F 10" == "F10").
    token = re.compile(
        r"(?<!\w)"
        + r"\s?".join(
            re.escape(char)
            for char in folded_id
        )
        + r"(?!\w)"
    )

    if token.search(folded_text):
        return True

    parts = _ID_PARTS.match(
        folded_id
    )

    if parts is None:
        return False

    prefix, number = parts.groups()

    if not prefix.strip():
        # Bare numbers are too ambiguous for ranges.
        return False

    escaped = re.escape(prefix)

    series = re.compile(
        r"(?<!\w)"
        + escaped
        + r"(\d+)\s*-\s*(?:"
        + escaped
        + r")?(\d+)(?!\w)"
    )

    value = int(number)

    for match in series.finditer(
        folded_text
    ):

        low = int(match.group(1))
        high = int(match.group(2))

        if (
            low < high
            and high - low <= _MAX_ID_RANGE
            and low <= value <= high
        ):
            return True

    return False


# =========================================================
# Context expansion
# =========================================================


def _is_sentence_boundary(
    text: str,
    index: int,
) -> bool:
    """
    True when text[index] ends a sentence.

    A period only ends a sentence when followed by
    whitespace and then an uppercase letter (or the end of
    the paragraph). This keeps dates (31.12.2027), decimal
    numbers and section numbers (3.2.1) intact without any
    language-specific abbreviation list.
    """

    char = text[index]

    if char in _UNCASED_SENTENCE_END:
        return True

    if char not in _SENTENCE_END:
        return False

    following = index + 1

    if following >= len(text):
        return True

    if not text[following].isspace():
        return False

    while (
        following < len(text)
        and text[following].isspace()
    ):

        if text[
            following:following + 2
        ] == "\n\n":
            return True

        following += 1

    if following >= len(text):
        return True

    return text[following].isupper()


def expand_to_context(
    text: str,
    span: TextSpan,
    *,
    max_chars: int = 500,
) -> TextSpan:
    """
    Expand a span to its enclosing sentence, bounded by the
    enclosing paragraph. Falls back to the enclosing line(s)
    when the sentence is longer than max_chars (e.g. table
    rows without punctuation), and to the span itself as a
    last resort.
    """

    paragraph_start = text.rfind(
        "\n\n",
        0,
        span.start,
    )

    paragraph_start = (
        0
        if paragraph_start < 0
        else paragraph_start + 2
    )

    paragraph_end = text.find(
        "\n\n",
        span.end,
    )

    if paragraph_end < 0:
        paragraph_end = len(text)

    start = paragraph_start

    for index in range(
        span.start - 1,
        paragraph_start - 1,
        -1,
    ):

        if _is_sentence_boundary(
            text,
            index,
        ):
            start = index + 1
            break

    end = paragraph_end

    for index in range(
        span.end,
        paragraph_end,
    ):

        if _is_sentence_boundary(
            text,
            index,
        ):
            end = index + 1
            break

    candidate = _strip_span(
        text,
        TextSpan(
            start,
            max(
                end,
                span.end,
            ),
        ),
    )

    if (
        candidate.end - candidate.start
        <= max_chars
    ):
        return candidate

    line_start = text.rfind(
        "\n",
        0,
        span.start,
    ) + 1

    line_end = text.find(
        "\n",
        span.end,
    )

    if line_end < 0:
        line_end = len(text)

    line = _strip_span(
        text,
        TextSpan(
            line_start,
            line_end,
        ),
    )

    if (
        line.end - line.start
        <= max_chars
    ):
        return line

    return span


def _strip_span(
    text: str,
    span: TextSpan,
) -> TextSpan:

    start = span.start
    end = span.end

    while (
        start < end
        and text[start].isspace()
    ):
        start += 1

    while (
        end > start
        and text[end - 1].isspace()
    ):
        end -= 1

    return TextSpan(
        start,
        end,
    )


# =========================================================
# Provenance
# =========================================================


def source_for_span(
    chunk: DocumentChunk,
    span: TextSpan,
) -> SourceReference:
    """
    Resolve a chunk span to page and block provenance.

    Uses the chunk's block spans when available. Without
    them, a page is only reported when the whole chunk lies
    on a single page; an uncertain page is reported as None
    rather than guessed.
    """

    quote = chunk.text[
        span.start:span.end
    ]

    if chunk.block_spans:

        covered = [
            block
            for block in chunk.block_spans
            if block.start < span.end
            and span.start < block.end
        ]

        if covered:

            return SourceReference(
                document_id=(
                    chunk.document_id
                ),
                page=covered[0].page,
                block_ids=[
                    block.block_id
                    for block in covered
                ],
                quote=quote,
            )

    single_page = (
        chunk.pages[0]
        if len(chunk.pages) == 1
        else None
    )

    return SourceReference(
        document_id=chunk.document_id,
        page=single_page,
        block_ids=list(
            chunk.block_ids
        ),
        quote=quote,
    )


def ground(
    quote: str | None,
    chunk: DocumentChunk,
    *,
    within: TextSpan | None = None,
) -> GroundedQuote | None:
    """
    Locate a model-supplied quote in a chunk and return the
    exact original span with provenance, or None when the
    quote is not present in the source.
    """

    if not quote:
        return None

    span = locate(
        quote,
        chunk.text,
        within=within,
    )

    if span is None:
        return None

    return GroundedQuote(
        text=chunk.text[
            span.start:span.end
        ],
        span=span,
        source=source_for_span(
            chunk,
            span,
        ),
    )


def ground_with_context(
    anchor: str | None,
    chunk: DocumentChunk,
    *,
    max_chars: int = 500,
) -> GroundedQuote | None:
    """
    Locate a short anchor and return its enclosing sentence
    (or line) as the evidence quote.
    """

    grounded = ground(
        anchor,
        chunk,
    )

    if grounded is None:
        return None

    return context_quote(
        chunk,
        grounded.span,
        max_chars=max_chars,
    )


def context_quote(
    chunk: DocumentChunk,
    span: TextSpan,
    *,
    max_chars: int = 500,
) -> GroundedQuote:
    """
    Evidence quote for an already-located span: its
    enclosing sentence or line, with provenance.
    """

    span = expand_to_context(
        chunk.text,
        span,
        max_chars=max_chars,
    )

    return GroundedQuote(
        text=chunk.text[
            span.start:span.end
        ],
        span=span,
        source=source_for_span(
            chunk,
            span,
        ),
    )
