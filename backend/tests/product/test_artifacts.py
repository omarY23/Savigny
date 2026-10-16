# tests/product/test_artifacts.py

"""
Live artifact extraction against data/sample_tender.pdf.

Requires a running Ollama with the configured models.
Run from the backend directory:

    python -m tests.product.test_artifacts

Deterministic unit tests live in test_artifact_pipeline.py.
This module defines no pytest tests so collecting it never
calls an LLM.
"""

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product.grounding import (
    contains,
)

from app.product.extraction.artifacts import (
    ArtifactExtractor,
)

from app.product.deduplication.artifacts import (
    ArtifactDeduplicator,
)


def _describe(artifact) -> None:

    print(
        f"  {artifact.requirement_type}"
        f" | {artifact.delivery_stage}"
        f" | {artifact.artifact_type}"
        f" | {artifact.artifact_id}"
        f" | {artifact.name}"
    )

    if artifact.source_requirement_id:
        print(
            "    requirement:",
            artifact.source_requirement_id,
        )

    if artifact.condition:
        print(
            "    condition:",
            artifact.condition,
        )

    for source in artifact.sources:
        print(
            f"    evidence (p. {source.page}):",
            source.quote,
        )


def main() -> None:

    document = DocumentParser(
        use_cache=True
    ).parse(
        "data/sample_tender.pdf"
    )

    chunks = StructuralChunker().chunk(
        document
    )

    router = LLMRouter()

    extractor = ArtifactExtractor(
        extractor_llm=router.fast(
            sensitivity=(
                DataSensitivity.CONFIDENTIAL
            )
        ),
        reviewer_llm=router.strong(
            sensitivity=(
                DataSensitivity.CONFIDENTIAL
            )
        ),
    )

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
                _describe(artifact)

        for artifact in extracted:

            assert artifact.sources

            assert all(
                contains(
                    quote,
                    chunk.text,
                )
                for quote in artifact.source_quotes
            )

            assert all(
                source.page in chunk.pages
                for source in artifact.sources
            )

        artifacts.extend(
            extracted
        )

    print(
        "\nRAW ARTIFACTS:",
        len(artifacts),
    )

    artifacts = (
        ArtifactDeduplicator()
        .deduplicate(
            artifacts
        )
    )

    print(
        "UNIQUE ARTIFACTS:",
        len(artifacts),
    )

    print(
        "\n--- UNIQUE ---"
    )

    for artifact in artifacts:
        _describe(artifact)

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


if __name__ == "__main__":
    main()
