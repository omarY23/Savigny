# app/parsing/deadline_normalizer.py
import re
from datetime import datetime

# ---------------------------------------------------------------------------
# Absolute date / date-time
# ---------------------------------------------------------------------------
# Negative lookaround guards prevent this from matching inside larger numbers
# like "1.500.000 EUR" (German thousands-separator formatting).
_DATE_TIME_RE = re.compile(
    r"(?<!\d)(?<!\.)"
    r"(\d{1,2})\.(\d{1,2})\.(\d{4})"
    r"(?:[,\s]+(\d{1,2}):(\d{2})(?:\s*Uhr)?(?:\s*[A-Za-zÄÖÜ]{2,6})?)?"
    r"(?!\d)"
)

_MONTHS_DE = {
    "januar": 1, "februar": 2, "märz": 3, "maerz": 3, "april": 4, "mai": 5,
    "juni": 6, "juli": 7, "august": 8, "september": 9, "oktober": 10,
    "november": 11, "dezember": 12,
}
_MONTH_NAME_DATE_RE = re.compile(
    r"(\d{1,2})\.?\s*(" + "|".join(_MONTHS_DE.keys()) + r")\s+(\d{4})",
    re.IGNORECASE,
)

_COMPRESSED_RANGE_RE = re.compile(r"(\d{1,2})\.\s*-\s*(\d{1,2})\.(\d{1,2})\.(\d{4})")

_RANGE_RE = re.compile(
    r"(?:(?:vom|von|im Zeitraum)\s+)?(.+?)\s+bis\s+(.+)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Durations — digit-based and spelled-out German number words.
# Small numbers only (1-31): durations in tender text are almost always small.
# ---------------------------------------------------------------------------
_NUMBER_WORDS_DE = {
    "ein": 1, "eine": 1, "eins": 1, "zwei": 2, "drei": 3, "vier": 4,
    "fuenf": 5, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9,
    "zehn": 10, "elf": 11, "zwoelf": 12, "zwölf": 12, "dreizehn": 13,
    "vierzehn": 14, "fuenfzehn": 15, "fünfzehn": 15, "sechzehn": 16,
    "siebzehn": 17, "achtzehn": 18, "neunzehn": 19, "zwanzig": 20,
    "dreissig": 30, "dreißig": 30,
}
_NUMBER_WORD_ALT = "|".join(
    sorted(_NUMBER_WORDS_DE.keys(), key=len, reverse=True)
)

_TIME_UNIT = r"(Werktag(?:e|en)?|Tag(?:e|en)?|Wochen?|Monate?n?|Jahre?n?|Stunden?|Minuten?)"

_DURATION_DIGIT_RE = re.compile(rf"\d+\s*{_TIME_UNIT}", re.IGNORECASE)
_DURATION_WORD_RE = re.compile(rf"\b(?:{_NUMBER_WORD_ALT})\s+{_TIME_UNIT}\b", re.IGNORECASE)

# Captures a following noun after a relational preposition, e.g.
# "nach Zuschlag" -> "Zuschlag". Generic — not tied to any specific word.
_RELATIVE_TRIGGER_RE = re.compile(
    r"\b(?:nach|vor|ab|seit)\s+([A-ZÄÖÜ][\wäöüß]*(?:\s+[A-ZÄÖÜ][\wäöüß]*)?)"
)


def _parse_single(expr: str) -> datetime | None:
    m = _DATE_TIME_RE.search(expr)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        hour = int(m.group(4)) if m.group(4) else 0
        minute = int(m.group(5)) if m.group(5) else 0
        try:
            return datetime(year, month, day, hour, minute)
        except ValueError:
            pass

    m = _MONTH_NAME_DATE_RE.search(expr)
    if m:
        day = int(m.group(1))
        month = _MONTHS_DE[m.group(2).lower()]
        year = int(m.group(3))
        try:
            return datetime(year, month, day)
        except ValueError:
            return None

    return None


def _parse_range(expr: str) -> tuple[datetime | None, datetime | None]:
    cm = _COMPRESSED_RANGE_RE.search(expr)
    if cm:
        d1, d2, month, year = cm.groups()
        try:
            return (
                datetime(int(year), int(month), int(d1)),
                datetime(int(year), int(month), int(d2)),
            )
        except ValueError:
            return None, None

    rm = _RANGE_RE.search(expr)
    if rm:
        return _parse_single(rm.group(1)), _parse_single(rm.group(2))

    return None, None


def _find_duration(expr: str) -> str | None:
    m = _DURATION_DIGIT_RE.search(expr) or _DURATION_WORD_RE.search(expr)
    return m.group(0) if m else None


def _has_temporal_signal(expr: str) -> bool:
    """Does this expression actually contain a date or duration? Independent
    of grounding — this is what catches sentences that were copied verbatim
    from the source (so they pass the grounding check) but contain no real
    temporal evidence at all, e.g. a plain eligibility requirement."""
    return bool(
        _DATE_TIME_RE.search(expr)
        or _MONTH_NAME_DATE_RE.search(expr)
        or _COMPRESSED_RANGE_RE.search(expr)
        or _find_duration(expr)
    )


def _infer_temporal_kind(raw) -> str | None:
    if raw.temporal_kind:
        return raw.temporal_kind
    if raw.relative_expression or _find_duration(raw.raw_temporal_expression):
        return "relative"
    start, end = _parse_range(raw.raw_temporal_expression)
    if start and end:
        return "range"
    if _parse_single(raw.raw_temporal_expression):
        return "absolute"
    return None


def _infer_title(raw) -> str:
    if raw.title.strip():
        return raw.title.strip()
    quote = raw.source_quote
    idx = quote.find(raw.raw_temporal_expression)
    if idx > 0:
        prefix = quote[:idx].strip(" :\t-")
        if prefix:
            return prefix
    return raw.deadline_type.strip() or "Unnamed deadline"


def normalize_deadline(raw, chunk_text: str, page: int | None):
    from app.models.extraction import TenderDeadline

    expr = raw.raw_temporal_expression.strip()

    if expr not in chunk_text:
        return None  # grounding check: reject fabricated/hallucinated quotes

    if not _has_temporal_signal(expr):
        return None  # no actual date/duration in the "temporal" expression — reject

    kind = _infer_temporal_kind(raw)
    if kind is None:
        return None

    date = start_date = end_date = None
    relative_expression = raw.relative_expression
    relative_to = raw.relative_to
    parsed_ok = True

    if kind == "absolute":
        date = _parse_single(expr)
        parsed_ok = date is not None

    elif kind == "range":
        start_date, end_date = _parse_range(expr)
        parsed_ok = start_date is not None and end_date is not None

    elif kind == "relative":
        if not relative_expression:
            relative_expression = _find_duration(expr)
        if not relative_to:
            tm = _RELATIVE_TRIGGER_RE.search(expr)
            relative_to = tm.group(1) if tm else None
        parsed_ok = bool(relative_expression)

    return TenderDeadline(
        title=_infer_title(raw),
        deadline_type=raw.deadline_type.strip() or kind,
        temporal_kind=kind,
        date=date,
        start_date=start_date,
        end_date=end_date,
        relative_expression=relative_expression,
        relative_to=relative_to,
        raw_temporal_expression=expr,
        source_quote=raw.source_quote,
        page=page,
        parsed_ok=parsed_ok,
    )