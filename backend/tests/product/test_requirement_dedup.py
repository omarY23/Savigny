# tests/product/test_requirement_dedup.py

from app.product.deduplication.requirements import (
    RequirementDeduplicator,
)
from app.product.extraction.requirements import (
    RequirementExtractor,
)
from app.product.models.requirements import (
    RawRequirement,
    Requirement,
    RequirementCategory,
    RequirementCondition,
    RequirementExtraction,
    RequirementSource,
    RequirementType,
)
from tests.fakes import FakeLLM, make_chunk


def _requirement(
    *,
    requirement_id=None,
    title="Projektplan",
    description="Der Bieter muss einen Projektplan vorlegen.",
    quote="einen detaillierten Projektplan vorlegen",
    page=5,
    requirement_type=RequirementType.REQUIRED,
    category=RequirementCategory.DELIVERY,
    conditions=None,
) -> Requirement:
    return Requirement(
        requirement_id=requirement_id,
        title=title,
        description=description,
        requirement_type=requirement_type,
        category=category,
        conditions=conditions or [],
        sources=[
            RequirementSource(
                document_id="doc-1",
                page=page,
                block_ids=[f"p{page}-b1"],
                quote=quote,
            )
        ],
    )


def _dedupe(*requirements):
    return RequirementDeduplicator().deduplicate(list(requirements))


# ---------- 1. identifier ----------


def test_same_id_merges_and_keeps_every_source() -> None:
    summary = _requirement(requirement_id="R014", quote="Projektplan", page=3)
    clause = _requirement(
        requirement_id="R014",
        title="Detaillierter Projektplan",
        quote="einen detaillierten Projektplan vorlegen",
        page=7,
    )

    [merged] = _dedupe(summary, clause)

    assert merged.requirement_id == "R014"
    assert [source.page for source in merged.sources] == [3, 7]


def test_id_comparison_ignores_case_and_spacing() -> None:
    assert len(
        _dedupe(
            _requirement(requirement_id="R014"),
            _requirement(requirement_id="r 014", page=9),
        )
    ) == 1


def test_different_ids_are_never_merged() -> None:
    # Same wording, different clauses.
    assert len(
        _dedupe(
            _requirement(requirement_id="R014"),
            _requirement(requirement_id="R015"),
        )
    ) == 2


# ---------- 2. grounded quote ----------


def test_same_quote_and_agreeing_content_merges() -> None:
    first = _requirement(page=5)
    overlap = _requirement(
        title="projektplan",
        description="Der Bieter muss einen Projektplan vorlegen.",
        page=5,
    )

    [merged] = _dedupe(first, overlap)

    # Same statement: one source, not two.
    assert len(merged.sources) == 1


def test_quote_match_adopts_identifier() -> None:
    without_id = _requirement()
    with_id = _requirement(requirement_id="R014", page=5)

    [merged] = _dedupe(without_id, with_id)

    assert merged.requirement_id == "R014"


def test_split_obligations_from_one_sentence_stay_separate() -> None:
    quote = "Der Bieter muss ISO 27001 und ISO 9001 nachweisen."
    iso27001 = _requirement(
        title="ISO 27001",
        description="Nachweis ISO 27001",
        quote=quote,
        category=RequirementCategory.SECURITY,
    )
    iso9001 = _requirement(
        title="ISO 9001",
        description="Nachweis ISO 9001",
        quote=quote,
        category=RequirementCategory.SECURITY,
    )

    assert len(_dedupe(iso27001, iso9001)) == 2


def test_quote_match_with_different_category_is_not_merged() -> None:
    assert len(
        _dedupe(
            _requirement(),
            _requirement(category=RequirementCategory.TECHNICAL),
        )
    ) == 2


def test_ambiguous_quote_match_is_not_merged() -> None:
    first = _requirement(requirement_id="R1", quote="shared")
    second = _requirement(requirement_id="R2", quote="shared")
    loose = _requirement(quote="shared")

    assert len(_dedupe(first, second, loose)) == 3


# ---------- 3. description ----------


def test_identical_description_merges() -> None:
    first = _requirement(quote="Quote A", page=1)
    second = _requirement(
        title="Anderer Titel",
        description="  der bieter MUSS einen Projektplan vorlegen. ",
        quote="Quote B",
        page=2,
    )

    [merged] = _dedupe(first, second)

    assert [source.quote for source in merged.sources] == ["Quote A", "Quote B"]


def test_similar_but_different_descriptions_are_not_merged() -> None:
    assert len(
        _dedupe(
            _requirement(quote="A", description="Projektplan vorlegen."),
            _requirement(quote="B", description="Projektplan aktualisieren."),
        )
    ) == 2


# ---------- merging ----------


def test_merge_keeps_stricter_type_and_unites_conditions() -> None:
    optional = _requirement(
        requirement_id="R1",
        requirement_type=RequirementType.OPTIONAL,
        conditions=[RequirementCondition(label="Plan provided")],
    )
    required = _requirement(
        requirement_id="R1",
        requirement_type=RequirementType.REQUIRED,
        conditions=[
            RequirementCondition(label="plan provided"),
            RequirementCondition(label="Plan signed"),
        ],
        page=8,
    )

    [merged] = _dedupe(optional, required)

    assert merged.requirement_type == RequirementType.REQUIRED
    assert [condition.label for condition in merged.conditions] == [
        "Plan provided",
        "Plan signed",
    ]


def test_dedup_preserves_order_and_does_not_mutate_inputs() -> None:
    a = _requirement(requirement_id="A", quote="a")
    b = _requirement(requirement_id="B", quote="b")
    a_again = _requirement(requirement_id="A", quote="a2", page=9)

    result = _dedupe(a, b, a_again)

    assert [item.requirement_id for item in result] == ["A", "B"]
    assert len(a.sources) == 1


# ---------- extractor grounding ----------


CHUNK = make_chunk(
    [
        (11, "R066 - MUSS: Der Bieter muss ein\nISMS betreiben."),
        (12, "R067 - MUSS: Der Bieter muss Backups\ntaeglich erstellen."),
    ]
)


def _raw(**overrides) -> RawRequirement:
    values = {
        "requirement_id": "R067",
        "title": "Backups",
        "description": "Tägliche Backups",
        "requirement_type": "required",
        "category": "security",
        "required_document": None,
        "condition": None,
        "evidence_anchor": "Der Bieter muss Backups taeglich erstellen",
    }
    values.update(overrides)
    return RawRequirement(**values)


def _extract(*raws):
    llm = FakeLLM(RequirementExtraction(requirements=list(raws)))
    return RequirementExtractor(llm=llm).extract(CHUNK)


def test_anchor_across_line_break_is_grounded_on_exact_page() -> None:
    requirement = next(item for item in _extract(_raw()) if item.requirement_id == "R067")

    assert requirement.requirement_id == "R067"
    assert requirement.sources[0].page == 12
    assert requirement.sources[0].block_ids == ["p12-b2"]
    assert requirement.sources[0].document_id == "doc-1"
    # Exact source text, including the original line break.
    assert requirement.sources[0].quote == (
        "R067 - MUSS: Der Bieter muss Backups\ntaeglich erstellen."
    )


def test_requirement_id_of_another_statement_is_corrected_from_source() -> None:
    requirements = {item.requirement_id: item for item in _extract(_raw(requirement_id="R066"))}
    assert "Backups" in requirements["R067"].description
    assert "ISMS" in requirements["R066"].description
    assert "Backups" not in requirements["R066"].description


def test_ungrounded_requirement_is_dropped() -> None:
    chunk = make_chunk([(1, "The bidder must submit a plan.")])
    llm = FakeLLM(RequirementExtraction(requirements=[_raw(evidence_anchor="invented text")]))
    assert RequirementExtractor(llm).extract(chunk) == []


def test_condition_uses_presence_vocabulary() -> None:
    requirements = _extract(
        _raw(
            requirement_type="conditional",
            condition="Bei Einsatz von Unterauftragnehmern",
        )
    )
    requirement = next(item for item in requirements if item.requirement_id == "R067")

    assert requirement.condition.operator == "present"
    assert requirement.condition.check_type == "presence"
