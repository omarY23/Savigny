# app/product/analyzer.py

from collections.abc import Callable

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
            or StructuralChunker()
        )

        self.decompose = (
            decompose
        )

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

        for index, chunk in enumerate(chunks):

            if on_progress is not None:
                on_progress(index, len(chunks))

            requirements.extend(
                self.requirements.extract(
                    chunk
                )
            )

            deadlines.extend(
                self.deadlines.extract(
                    chunk
                )
            )

            artifacts.extend(
                self.artifacts.extract(
                    chunk
                )
            )

        if on_progress is not None:
            on_progress(len(chunks), len(chunks))

        requirements = (
            self.requirement_deduplicator
            .deduplicate(
                requirements
            )
        )

        # Decompose after deduplication: each requirement
        # is decomposed once, in batches.
        if (
            self.decompose
            and requirements
        ):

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

        return TenderAnalysis(
            requirements=(
                requirements
            ),
            deadlines=deadlines,
            artifacts=artifacts,
        )
