# tests/product/test_grounding.py

from app.documents.models import DocumentChunk
from app.product.grounding import (
    TextSpan,
    context_quote,
    expand_to_context,
    fold,
    ground,
    ground_with_context,
    locate,
)
from tests.fakes import make_chunk


# ---------- locate ----------


def test_locate_ignores_case_and_whitespace() -> None:
    text = "Der Bieter MUSS\n  das Formblatt\nF01 einreichen."
    span = locate("muss das formblatt f01", text)

    assert span is not None
    assert text[span.start:span.end] == "MUSS\n  das Formblatt\nF01"


def test_locate_offsets_survive_length_changing_casefold() -> None:
    # "ß".casefold() == "ss": naive casefold+find shifts
    # every offset after the sharp s.
    text = "Maßnahmen: Straße und Gefahrenübergang bis 31.12.2027."
    span = locate("bis 31.12.2027", text)

    assert span is not None
    assert text[span.start:span.end] == "bis 31.12.2027"


def test_locate_matches_sharp_s_against_ss() -> None:
    text = "Die Straße ist gesperrt."
    span = locate("STRASSE", text)

    assert text[span.start:span.end] == "Straße"


def test_locate_normalizes_typographic_characters() -> None:
    text = "Zeitraum 03.11.2026 – 06.11.2026 „verbindlich“"
    span = locate('03.11.2026 - 06.11.2026 "verbindlich"', text)

    assert span is not None
    assert text[span.start:span.end].startswith("03.11.2026 –")


def test_locate_joins_line_break_hyphenation() -> None:
    text = "Das Ange-\nbot muss vollständig sein."
    span = locate("Angebot muss", text)

    assert span is not None
    assert text[span.start:span.end] == "Ange-\nbot muss"


def test_locate_does_not_join_real_hyphens() -> None:
    text = "Formblätter F01-\nF07 einreichen"
    # Uppercase continuation: not hyphenation.
    assert locate("F01F07", text) is None


def test_locate_is_not_fuzzy() -> None:
    assert locate("15.10.2027", "Frist: 15.10.2026") is None
    assert locate("", "anything") is None


def test_locate_within_restricts_the_search() -> None:
    text = "A: 15.10.2026. B: 15.10.2026."
    second = TextSpan(15, len(text))

    span = locate("15.10.2026", text, within=second)

    assert span.start == text.rindex("15.10.2026")


def test_fold() -> None:
    assert fold("  Straße\nF01 ") == fold("STRASSE f01")


# ---------- context ----------


def test_context_keeps_dates_and_numbers_intact() -> None:
    text = (
        "Einleitung. R033 - MUSS: Die Versicherungsnachweise "
        "muessen bis zum 31.12.2027 gueltig sein. Danach folgt "
        "Abschnitt 3.2.1."
    )
    span = locate("31.12.2027", text)
    context = expand_to_context(text, span)

    assert text[context.start:context.end] == (
        "R033 - MUSS: Die Versicherungsnachweise muessen "
        "bis zum 31.12.2027 gueltig sein."
    )


def test_context_falls_back_to_line_for_long_tables() -> None:
    rows = "\n".join(
        f"| F{index:02d} | Formular {index} | Ja |"
        for index in range(1, 40)
    )
    span = locate("F08", rows)
    context = expand_to_context(rows, span, max_chars=200)

    assert rows[context.start:context.end] == "| F08 | Formular 8 | Ja |"


# ---------- provenance ----------


def test_ground_resolves_exact_page_and_block() -> None:
    chunk = make_chunk(
        [
            (11, "Abschnitt 18 Fristen"),
            (12, "Angebote muessen am 15.10.2026 eingehen."),
            (13, "Bindefrist bis 31.01.2027."),
        ]
    )

    grounded = ground("bindefrist bis 31.01.2027", chunk)

    assert grounded.text == "Bindefrist bis 31.01.2027"
    assert grounded.source.page == 13
    assert grounded.source.block_ids == ["p13-b3"]
    assert grounded.source.document_id == "doc-1"


def test_ground_spanning_blocks_reports_all_blocks() -> None:
    chunk = make_chunk(
        [
            (4, "Der Bieter muss"),
            (5, "ein Zertifikat vorlegen."),
        ]
    )

    grounded = ground("muss ein Zertifikat", chunk)

    assert grounded.source.page == 4
    assert grounded.source.block_ids == ["p4-b1", "p5-b2"]


def test_ground_rejects_text_not_in_source() -> None:
    chunk = make_chunk([(1, "Nur dieser Text.")])

    assert ground("anderer Text", chunk) is None
    assert ground(None, chunk) is None


def test_ground_with_context_returns_sentence_and_page() -> None:
    chunk = make_chunk(
        [
            (2, "Einleitung."),
            (3, "Erste Regel. Das Formblatt F05 ist einzureichen. Ende."),
        ]
    )

    grounded = ground_with_context("F05", chunk)

    assert grounded.text == "Das Formblatt F05 ist einzureichen."
    assert grounded.source.page == 3


def test_context_quote_uses_existing_span() -> None:
    chunk = make_chunk([(1, "Satz eins. Satz zwei mit F01.")])
    span = locate("F01", chunk.text)

    assert context_quote(chunk, span).text == "Satz zwei mit F01."


def test_chunk_without_block_spans_never_guesses_page() -> None:
    chunk = DocumentChunk(
        id="c",
        document_id="d",
        text="Seite eins. Seite zwei.",
        pages=[1, 2],
        block_ids=["a", "b"],
    )

    grounded = ground("Seite zwei", chunk)

    assert grounded.source.page is None
    assert grounded.source.block_ids == ["a", "b"]

    single = DocumentChunk(
        id="c",
        document_id="d",
        text="Seite eins.",
        pages=[7],
    )

    assert ground("eins", single).source.page == 7
