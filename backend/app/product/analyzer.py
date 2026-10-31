# app/product/analyzer.py

from collections.abc import Callable
import logging
from app.documents.chunking.pages import PageContextChunker
from app.product.reconciliation import DocumentReconciler, reconcile_deadlines

from app.documents.chunking import (
    StructuralChunker,
)

from app.documents.models import (
    ParsedDocument,
)

from app.llm.router import (
    LLMRouter,
)

from app.llm.policy import (
    DataSensitivity,
)

from app.product.deduplication import (
    ArtifactDeduplicator,
    DeadlineDeduplicator,
    RequirementDeduplicator,
)

from app.product.extraction import (
    ArtifactExtractor,
    DeadlineExtractor,
    RequirementDecomposer,
    RequirementExtractor,
)

from app.product.models.compliance import (
    TenderAnalysis,
)

from app.product.normalization.temporal import (
    TemporalParser,
)

logger = logging.getLogger(__name__)


class TenderAnalyzer:
    """
    Tender-side analysis pipeline:

        chunks
          -> requirements, deadlines, artifacts (per chunk)
          -> deduplication (per kind)
          -> requirement decomposition (deduplicated set)

    Security: models are chosen by the LLM router. External
    providers are only used when the caller passes
    allow_external=True AND the router policy allows
    external processing for the document's sensitivity.
    """

    def __init__(
        self,
        *,
        llm_router: LLMRouter,
        sensitivity: DataSensitivity = (
            DataSensitivity.CONFIDENTIAL
        ),
        allow_external: bool = False,
        chunker: (
            StructuralChunker
            | None
        ) = None,
        decompose: bool = True,
        reconcile: bool = True,
        temporal_parser: (
            TemporalParser
            | None
        ) = None,
    ):

        self.llm_router = (
            llm_router
        )

        self.sensitivity = (
            sensitivity
        )

        self.chunker = (
            chunker
            or PageContextChunker()
        )

        self.decompose = (
            decompose
        )
        self.reconcile = reconcile

        fast_llm = (
            self.llm_router.fast(
                sensitivity=sensitivity,
                allow_external=allow_external,
            )
        )

        strong_llm = (
            self.llm_router.strong(
                sensitivity=sensitivity,
                allow_external=allow_external,
            )
        )

        self.requirements = (
            RequirementExtractor(
                llm=fast_llm
            )
        )

        self.deadlines = (
            DeadlineExtractor(
                llm=fast_llm,
                temporal_parser=(
                    temporal_parser
                ),
            )
        )

        self.artifacts = (
            ArtifactExtractor(
                extractor_llm=(
                    fast_llm
                ),
                reviewer_llm=(
                    strong_llm
                ),
            )
        )

        self.requirement_deduplicator = (
            RequirementDeduplicator()
        )

        self.artifact_deduplicator = (
            ArtifactDeduplicator()
        )

        self.deadline_deduplicator = (
            DeadlineDeduplicator()
        )

        self.decomposer = (
            RequirementDecomposer(
                llm=strong_llm
            )
        )
        self.reconciler = DocumentReconciler(strong_llm, self.requirements, self.deadlines)

    def analyze(
        self,
        document: ParsedDocument,
        *,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> TenderAnalysis:
        """
        on_progress(done, total) is called after each chunk
        so long local-model runs can report progress.
        """

        chunks = (
            self.chunker.chunk(
                document
            )
        )

        requirements = []

        deadlines = []

        artifacts = []
        total = len(chunks) + (2 if self.reconcile else 0)

        for index, chunk in enumerate(chunks):
            logger.info("Extraction stage: chunk=%d/%d stage=requirements", index + 1, len(chunks))

            if on_progress is not None:
                on_progress(index, total)

            requirements.extend(
                self.requirements.extract(
                    chunk
                )
            )

            logger.info("Extraction stage: chunk=%d/%d stage=deadlines", index + 1, len(chunks))
            deadlines.extend(
                self.deadlines.extract(
                    chunk
                )
            )

            logger.info("Extraction stage: chunk=%d/%d stage=artifacts", index + 1, len(chunks))
            artifacts.extend(
                self.artifacts.extract(
                    chunk
                )
            )

        requirements = (
            self.requirement_deduplicator
            .deduplicate(
                requirements
            )
        )

        if self.reconcile:
            logger.info("Reconciliation started: stage=requirements requirements=%d deadlines=%d artifacts=%d",
                        len(requirements), len(deadlines), len(artifacts))
            if on_progress:
                on_progress(len(chunks), total)
            requirements, recovered_deadlines = self.reconciler.review_requirements(document, requirements)
            requirements = self.requirement_deduplicator.deduplicate(requirements)
            deadlines = reconcile_deadlines(deadlines, recovered_deadlines, document)
            artifacts = self.artifact_deduplicator.deduplicate(artifacts)
            if on_progress:
                on_progress(len(chunks) + 1, total)
            logger.info("Reconciliation started: stage=artifacts artifacts=%d", len(artifacts))
            artifacts = self.reconciler.review_artifacts(document, artifacts, requirements)

        # Decompose after deduplication: each requirement
        # is decomposed once, in batches.
        if (
            self.decompose
            and requirements
        ):

            logger.info("Analysis stage: stage=decomposition requirements=%d", len(requirements))
            decomposed = (
                self.decomposer.decompose(
                    requirements
                )
            )

            for requirement, conditions in zip(
                requirements,
                decomposed,
            ):

                requirement.conditions = (
                    conditions
                )

        deadlines = (
            self.deadline_deduplicator
            .deduplicate(
                deadlines
            )
        )

        artifacts = (
            self.artifact_deduplicator
            .deduplicate(
                artifacts
            )
        )

        if self.reconcile and deadlines:
            logger.info("Reconciliation started: stage=temporal_semantics deadlines=%d", len(deadlines))
            deadlines = self.reconciler.review_deadlines(document, deadlines)
            deadlines = self.deadline_deduplicator.deduplicate(deadlines)

        if on_progress:
            on_progress(total, total)
        return TenderAnalysis(
            requirements=(
                requirements
            ),
            deadlines=deadlines,
            artifacts=artifacts,
        )
