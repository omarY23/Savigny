# tests/product/test_requirements.py

from app.documents import (
    DocumentParser,
    StructuralChunker,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product.extraction.requirements import (
    RequirementExtractor,
)

# Live LLM script: run with
#     python -m tests.product.test_requirements
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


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

    llm = router.fast(
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        )
    )

    extractor = RequirementExtractor(
        llm=llm
    )


    # =========================================================
    # Extraction
    # =========================================================

    requirements = []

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
                f"{len(extracted)} requirements"
            )

            for requirement in extracted:

                print(
                    f"  "
                    f"{requirement.requirement_type.value}"
                    f" | "
                    f"{requirement.category.value}"
                    f" | "
                    f"{requirement.requirement_id}"
                    f" | "
                    f"{requirement.title}"
                )

                for source in requirement.sources:

                    print(
                        "    page:",
                        source.page,
                    )

                    print(
                        "    evidence:",
                        source.quote,
                    )

        requirements.extend(
            extracted
        )


    # =========================================================
    # Results
    # =========================================================

    print(
        "\nTOTAL REQUIREMENTS:",
        len(requirements),
    )

    assert (
        len(requirements)
        > 0
    )

    assert all(
        requirement.title.strip()
        for requirement in requirements
    )

    assert all(
        requirement.sources
        for requirement in requirements
    )

    print(
        "\nREQUIREMENT EXTRACTION OK"
    )


if __name__ == "__main__":
    main()
