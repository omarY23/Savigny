# tests/product/test_analyzer_offline.py

"""
End-to-end TenderAnalyzer run with canned LLM output.

Checks the wiring: per-chunk extraction, deduplication of
every kind across chunks, decomposition after
deduplication, and the external-routing flag.
"""

from app.documents.chunking.structural import (
    StructuralChunker,
)
from app.documents.models import (
    DocumentBlock,
    ParsedDocument,
)
from app.llm.policy import DataSensitivity
from app.product.analyzer import TenderAnalyzer
from app.product.extraction.decomposition import (
    DecompositionBatch,
    DecompositionItem,
)
from app.product.models.artifacts import (
    ArtifactDecision,
    ArtifactDecisionBatch,
    ArtifactExtraction,
    RawArtifact,
)
from app.product.models.deadlines import (
    DeadlineExtraction,
    RawTenderDeadline,
)
from app.product.models.requirements import (
    RawRequirement,
    RequirementCondition,
    RequirementExtraction,
)
from tests.fakes import FakeLLM


# The same clause appears on page 1 (summary) and page 2
# (detailed section); each page becomes its own chunk.
STATEMENT = (
    "R138 - MUSS: Angebote muessen spaetestens am "
    "15.10.2026 um 12:00 Uhr CET eingegangen sein. "
    "Das Preisblatt F10 ist beizufuegen."
)

DOCUMENT = ParsedDocument(
    id="tender-1",
    filename="tender.pdf",
    page_count=2,
    blocks=[
        DocumentBlock(id="p1-b1", page=1, text=STATEMENT),
        DocumentBlock(id="p2-b1", page=2, text=STATEMENT),
    ],
)


RESPONSES = {
    RequirementExtraction: RequirementExtraction(
        requirements=[
            RawRequirement(
                requirement_id="R138",
                title="Angebotsfrist",
                description="Angebote muessen fristgerecht eingehen.",
                requirement_type="required",
                category="administrative",
                evidence_anchor="Angebote muessen spaetestens am 15.10.2026",
            )
        ]
    ),
    DeadlineExtraction: DeadlineExtraction(
        deadlines=[
            RawTenderDeadline(
                title="Angebotsfrist",
                deadline_type="submission",
                temporal_kind="absolute",
                raw_temporal_expression="15.10.2026 um 12:00 Uhr CET",
                source_quote="Angebote muessen spaetestens am 15.10.2026",
            )
        ]
    ),
    ArtifactExtraction: ArtifactExtraction(
        artifacts=[
            RawArtifact(
                artifact_id="F10",
                name="Preisblatt",
                artifact_type="price_schedule",
                delivery_stage="bid_submission",
                requirement_type="required",
                evidence_anchor="Das Preisblatt F10 ist beizufuegen",
            )
        ]
    ),
    ArtifactDecisionBatch: ArtifactDecisionBatch(
        decisions=[
            ArtifactDecision(candidate_index=0, is_artifact=True)
        ]
    ),
    DecompositionBatch: DecompositionBatch(
        items=[
            DecompositionItem(
                requirement_index=0,
                conditions=[
                    RequirementCondition(label="Angebot fristgerecht eingegangen")
                ],
            )
        ]
    ),
}


class FakeRouter:

    def __init__(self):
        self.llm = FakeLLM(RESPONSES)
        self.requests = []

    def fast(self, *, sensitivity, allow_external=False):
        self.requests.append(("fast", sensitivity, allow_external))
        return self.llm

    def strong(self, *, sensitivity, allow_external=False):
        self.requests.append(("strong", sensitivity, allow_external))
        return self.llm


def _analyze(**kwargs):
    router = FakeRouter()
    analyzer = TenderAnalyzer(
        reconcile=False,
        llm_router=router,
        # One chunk per page.
        chunker=StructuralChunker(
            max_chars=len(STATEMENT) + 10,
            overlap_chars=0,
        ),
        **kwargs,
    )
    return analyzer.analyze(DOCUMENT), router


def test_cross_chunk_duplicates_are_merged_with_provenance() -> None:
    analysis, _ = _analyze()

    [requirement] = analysis.requirements
    [deadline] = analysis.deadlines
    [artifact] = analysis.artifacts

    for item_sources in (
        requirement.sources,
        deadline.sources,
        artifact.sources,
    ):
        assert [source.page for source in item_sources] == [1, 2]
        assert all(
            source.document_id == "tender-1"
            for source in item_sources
        )

    assert requirement.requirement_id == "R138"
    assert deadline.timezone == "CET"
    assert artifact.artifact_id == "F10"


def test_decomposition_runs_once_after_deduplication() -> None:
    analysis, router = _analyze()

    decomposition_calls = [
        call
        for call in router.llm.calls
        if call["schema"] is DecompositionBatch
    ]

    assert len(decomposition_calls) == 1
    assert analysis.requirements[0].conditions[0].label == (
        "Angebot fristgerecht eingegangen"
    )


def test_decomposition_can_be_disabled() -> None:
    analysis, router = _analyze(decompose=False)

    assert analysis.requirements[0].conditions == []
    assert not any(
        call["schema"] is DecompositionBatch
        for call in router.llm.calls
    )


def test_external_routing_is_off_by_default_and_passed_through() -> None:
    _, router = _analyze()

    assert all(
        allow is False
        for _, _, allow in router.requests
    )

    _, router = _analyze(
        sensitivity=DataSensitivity.PUBLIC,
        allow_external=True,
    )

    assert all(
        sensitivity == DataSensitivity.PUBLIC and allow is True
        for _, sensitivity, allow in router.requests
    )
