# tests/product/test_artifact_pipeline.py

"""
Deterministic tests for artifact grounding, review
handling, normalization and deduplication.
"""

from app.product.deduplication.artifacts import (
    ArtifactDeduplicator,
)
from app.product.extraction.artifacts import (
    ArtifactExtractor,
)
from app.product.grounding import (
    identifier_in_text,
)
from app.product.models.artifacts import (
    ArtifactDecision,
    ArtifactDecisionBatch,
    ArtifactExtraction,
    RawArtifact,
)
from tests.fakes import FakeLLM, make_chunk


CHUNK = make_chunk(
    [
        (30, "| F05 | Versicherungsnachweis | Ja |"),
        (30, "| F08 | Subunternehmererklaerung | Falls zutreffend |"),
        (30, "| F10 | Preisblatt | Ja |"),
        (
            31,
            "R033 - MUSS: Die Versicherungsnachweise muessen "
            "mindestens bis zum 31.12.2027 gueltig sein.",
        ),
        (
            31,
            "R134 - MUSS: Das Preisblatt F10 darf in seiner "
            "Struktur nicht veraendert werden.",
        ),
        (
            31,
            "R132 - MUSS: Die Formblaetter F01-F07 muessen "
            "vollstaendig eingereicht werden.",
        ),
        (
            32,
            "R010 - MUSS: Der Bieter muss einen Betrieb in "
            "einem Rechenzentrum innerhalb der EU sicherstellen.",
        ),
        (
            32,
            "Das Angebot ist mit einer Maßnahmenübersicht "
            "einzureichen. Danach folgt Abschnitt 3.2.1.",
        ),
    ]
)


def _raw(**overrides) -> RawArtifact:
    values = {
        "artifact_id": "F10",
        "source_requirement_id": None,
        "name": "Preisblatt",
        "artifact_type": "price_schedule",
        "delivery_stage": "bid_submission",
        "requirement_type": "required",
        "condition": None,
        "evidence_anchor": "F10 | Preisblatt",
    }
    values.update(overrides)
    return RawArtifact(**values)


def _extract(raws, decisions=None, chunk=CHUNK):
    if decisions is None:
        decisions = [
            ArtifactDecision(candidate_index=index, is_artifact=True)
            for index in range(len(raws))
        ]

    candidates_llm = FakeLLM(ArtifactExtraction(artifacts=list(raws)))
    reviewer_llm = FakeLLM(ArtifactDecisionBatch(decisions=decisions))

    extractor = ArtifactExtractor(
        extractor_llm=candidates_llm,
        reviewer_llm=reviewer_llm,
    )

    return extractor.extract(chunk), reviewer_llm


# ---------- identifiers ----------


def test_identifier_must_be_a_whole_token() -> None:
    assert identifier_in_text("F10", "Formblatt F10 einreichen")
    assert not identifier_in_text("F1", "Formblatt F10 einreichen")
    assert identifier_in_text("f 10", "F10")


def test_identifier_inside_dash_range() -> None:
    assert identifier_in_text("F03", "Formblaetter F01-F07")
    assert identifier_in_text("F03", "Formblaetter F01 – F07")
    assert not identifier_in_text("F08", "Formblaetter F01-F07")
    # Word connectors are language-specific and
    # indistinguishable from lists: not expanded.
    assert not identifier_in_text("F03", "F01 und F07")


# ---------- extraction ----------


def test_table_row_artifact_is_grounded_with_exact_page() -> None:
    [artifact], _ = _extract([_raw()])

    assert artifact.artifact_id == "F10"
    assert artifact.name == "Preisblatt"
    assert artifact.page == 30
    assert artifact.block_ids == ["p30-b3"]
    assert artifact.source_quotes == ["| F10 | Preisblatt | Ja |"]
    assert artifact.sources[0].document_id == "doc-1"


def test_conditional_artifact_keeps_condition() -> None:
    [artifact], _ = _extract(
        [
            _raw(
                artifact_id="F08",
                name="Subunternehmererklaerung",
                artifact_type="declaration",
                delivery_stage="conditional_bid_submission",
                requirement_type="conditional",
                condition="Falls zutreffend",
                evidence_anchor="F08 | Subunternehmererklaerung",
            )
        ]
    )

    assert artifact.requirement_type == "conditional"
    assert artifact.condition == "Falls zutreffend"


def test_condition_dropped_for_unconditional_artifact() -> None:
    [artifact], _ = _extract([_raw(condition="irrelevant")])

    assert artifact.condition is None


def test_ungrounded_candidate_is_dropped_before_review() -> None:
    artifacts, reviewer = _extract(
        [_raw(evidence_anchor="not in the source")],
    )

    assert artifacts == []
    # Strong model is not called for nothing.
    assert reviewer.calls == []


def test_rejected_and_unreviewed_candidates_are_dropped() -> None:
    capability = _raw(
        artifact_id=None,
        name="Rechenzentrum innerhalb der EU",
        artifact_type="other",
        evidence_anchor="Rechenzentrum innerhalb der EU",
    )
    unreviewed = _raw()

    artifacts, _ = _extract(
        [capability, unreviewed],
        decisions=[
            ArtifactDecision(candidate_index=0, is_artifact=False),
        ],
    )

    assert artifacts == []


def test_artifact_id_not_in_evidence_is_removed() -> None:
    [artifact], _ = _extract([_raw(artifact_id="F99")])

    assert artifact.artifact_id is None


def test_requirement_id_is_not_used_as_artifact_id() -> None:
    [artifact], _ = _extract(
        [
            _raw(
                artifact_id="R134",
                source_requirement_id="R134",
                evidence_anchor="Das Preisblatt F10 darf",
            )
        ]
    )

    assert artifact.artifact_id is None
    assert artifact.source_requirement_id == "R134"


def test_artifact_id_from_dash_range() -> None:
    [artifact], _ = _extract(
        [
            _raw(
                artifact_id="F03",
                name="Formblatt F03",
                artifact_type="form",
                evidence_anchor="Formblaetter F01-F07",
            )
        ]
    )

    assert artifact.artifact_id == "F03"
    assert artifact.page == 31


def test_quote_survives_dates_and_sharp_s() -> None:
    [artifact], _ = _extract(
        [
            _raw(
                artifact_id=None,
                name="Maßnahmenübersicht",
                artifact_type="report",
                evidence_anchor="mit einer Maßnahmenübersicht",
            )
        ]
    )

    assert artifact.source_quotes == [
        "Das Angebot ist mit einer Maßnahmenübersicht einzureichen."
    ]


def test_name_takes_source_spelling() -> None:
    [artifact], _ = _extract([_raw(name="PREISBLATT")])

    assert artifact.name == "Preisblatt"


def test_reviewer_rename_must_exist_in_source() -> None:
    [renamed], _ = _extract(
        [_raw()],
        decisions=[
            ArtifactDecision(
                candidate_index=0,
                is_artifact=True,
                corrected_name="Price Schedule (translated)",
                corrected_artifact_type="form",
            )
        ],
    )

    assert renamed.name == "Preisblatt"
    assert renamed.artifact_type == "form"


# ---------- deduplication ----------


def test_same_identifier_merges_with_all_sources() -> None:
    table = _raw()
    clause = _raw(
        source_requirement_id="R134",
        evidence_anchor="Das Preisblatt F10 darf",
    )

    artifacts, _ = _extract([table, clause])
    [merged] = ArtifactDeduplicator().deduplicate(artifacts)

    assert [source.page for source in merged.sources] == [30, 31]
    assert merged.source_requirement_id == "R134"
    assert len(merged.source_quotes) == 2


def test_unnumbered_mention_merges_into_identified_artifact() -> None:
    table = _raw()
    mention = _raw(
        artifact_id=None,
        evidence_anchor="Das Preisblatt F10 darf",
    )

    artifacts, _ = _extract([table, mention])

    # The mention's anchor does contain F10, so make it a
    # true un-numbered mention for the test.
    artifacts[1].artifact_id = None

    [merged] = ArtifactDeduplicator().deduplicate(artifacts)

    assert merged.artifact_id == "F10"
    assert len(merged.sources) == 2


def test_ambiguous_name_is_not_merged() -> None:
    first = _raw(artifact_id="F05", name="Nachweis", evidence_anchor="F05")
    second = _raw(artifact_id="F08", name="Nachweis", evidence_anchor="F08")
    loose = _raw(artifact_id=None, name="Nachweis", evidence_anchor="F10")

    artifacts, _ = _extract([first, second, loose])

    assert len(ArtifactDeduplicator().deduplicate(artifacts)) == 3


def test_stricter_obligation_wins_on_merge() -> None:
    optional = _raw(
        artifact_id=None,
        requirement_type="optional",
        delivery_stage="on_request",
    )
    required = _raw(
        artifact_id=None,
        requirement_type="required",
        delivery_stage="bid_submission",
        evidence_anchor="Das Preisblatt F10 darf",
    )

    artifacts, _ = _extract([optional, required])
    [merged] = ArtifactDeduplicator().deduplicate(artifacts)

    assert merged.requirement_type == "required"
    assert merged.delivery_stage == "bid_submission"


def test_different_names_without_ids_stay_separate() -> None:
    artifacts, _ = _extract(
        [
            _raw(artifact_id=None, name="Preisblatt"),
            _raw(
                artifact_id=None,
                name="Versicherungsnachweis",
                artifact_type="evidence",
                evidence_anchor="F05 | Versicherungsnachweis",
            ),
        ]
    )

    assert len(ArtifactDeduplicator().deduplicate(artifacts)) == 2


def test_dedup_keeps_document_order_and_does_not_mutate() -> None:
    artifacts, _ = _extract(
        [
            _raw(
                artifact_id=None,
                name="Versicherungsnachweis",
                artifact_type="evidence",
                evidence_anchor="F05 | Versicherungsnachweis",
            ),
            _raw(),
            _raw(evidence_anchor="Das Preisblatt F10 darf"),
        ]
    )

    result = ArtifactDeduplicator().deduplicate(artifacts)

    assert [item.name for item in result] == [
        "Versicherungsnachweis",
        "Preisblatt",
    ]
    assert len(artifacts[1].sources) == 1
