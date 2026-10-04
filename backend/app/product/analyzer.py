# app/product/analyzer.py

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
)

from app.product.extraction import (
    ArtifactExtractor,
    DeadlineExtractor,
    RequirementExtractor,
)

from app.product.models.compliance import (
    TenderAnalysis,
)


class TenderAnalyzer:

    def __init__(
        self,
        *,
        llm_router: LLMRouter,
        sensitivity: DataSensitivity = (
            DataSensitivity.CONFIDENTIAL
        ),
        chunker: (
            StructuralChunker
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

        fast_llm = (
            self.llm_router.fast(
                sensitivity=sensitivity
            )
        )

        strong_llm = (
            self.llm_router.strong(
                sensitivity=sensitivity
            )
        )

        self.requirements = (
            RequirementExtractor(
                llm=fast_llm
            )
        )

        self.deadlines = (
            DeadlineExtractor(
                llm=fast_llm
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

        self.artifact_deduplicator = (
            ArtifactDeduplicator()
        )

        self.deadline_deduplicator = (
            DeadlineDeduplicator()
        )

    def analyze(
        self,
        document: ParsedDocument,
    ) -> TenderAnalysis:

        chunks = (
            self.chunker.chunk(
                document
            )
        )

        requirements = []

        deadlines = []

        artifacts = []

        for chunk in chunks:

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