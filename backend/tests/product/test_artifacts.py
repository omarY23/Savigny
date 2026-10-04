# tests/product/test_artifacts.py

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product.extraction.artifacts import (
    ArtifactExtractor,
)

from app.product.deduplication.artifacts import (
    ArtifactDeduplicator,
)


# =========================================================
# Setup
# =========================================================

parser = DocumentParser(
    use_cache=True
)

document = parser.parse(
    "data/sample_tender.pdf"
)

chunker = StructuralChunker()

chunks = chunker.chunk(
    document
)

router = LLMRouter()

fast_llm = router.fast(
    sensitivity=(
        DataSensitivity.CONFIDENTIAL
    )
)

strong_llm = router.strong(
    sensitivity=(
        DataSensitivity.CONFIDENTIAL
    )
)

extractor = ArtifactExtractor(
    extractor_llm=fast_llm,
    reviewer_llm=strong_llm,
)

deduplicator = (
    ArtifactDeduplicator()
)


# =========================================================
# Extraction
# =========================================================

artifacts = []

for index, chunk in enumerate(
    chunks,
    start=1,
):

    extracted = extractor.extract(
        chunk
    )

    if extracted:

        print(
            f"\nChunk {index}: "
            f"{len(extracted)} artifacts"
        )

        for artifact in extracted:

            print(
                f"  "
                f"{artifact.requirement_type}"
                f" | "
                f"{artifact.delivery_stage}"
                f" | "
                f"{artifact.artifact_type}"
                f" | "
                f"{artifact.artifact_id}"
                f" | "
                f"{artifact.name}"
            )

            if (
                artifact
                .source_requirement_id
            ):

                print(
                    "    requirement:",
                    artifact
                    .source_requirement_id,
                )

            if artifact.condition:

                print(
                    "    condition:",
                    artifact.condition,
                )

            print(
                "    page:",
                artifact.page,
            )

            for quote in (
                artifact.source_quotes
            ):

                print(
                    "    evidence:",
                    quote,
                )

    artifacts.extend(
        extracted
    )


print(
    "\nRAW ARTIFACTS:",
    len(artifacts),
)


# =========================================================
# Deduplication
# =========================================================

artifacts = (
    deduplicator.deduplicate(
        artifacts
    )
)


print(
    "UNIQUE ARTIFACTS:",
    len(artifacts),
)


# =========================================================
# Final output
# =========================================================

for artifact in artifacts:

    print(
        f"\n"
        f"{artifact.requirement_type}"
        f" | "
        f"{artifact.delivery_stage}"
        f" | "
        f"{artifact.artifact_type}"
        f" | "
        f"{artifact.artifact_id}"
        f" | "
        f"{artifact.name}"
    )

    if artifact.source_requirement_id:

        print(
            "  requirement:",
            artifact
            .source_requirement_id,
        )

    if artifact.condition:

        print(
            "  condition:",
            artifact.condition,
        )

    for quote in (
        artifact.source_quotes
    ):

        print(
            "  evidence:",
            quote,
        )


assert all(
    artifact.name.strip()
    for artifact in artifacts
)

assert all(
    artifact.source_quotes
    for artifact in artifacts
)


print(
    "\nARTIFACT EXTRACTION OK"
)