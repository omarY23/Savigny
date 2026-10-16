# tests/product/test_requirement_models.py

import time

from app.core.config import settings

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
#     python -m tests.product.test_requirement_models
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


    # =========================================================
    # IMPORTANT:
    # Disable LLM cache for this timing comparison.
    # This affects only this Python process.
    # =========================================================

    settings.llm_cache_enabled = False


    # =========================================================
    # Parse document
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

    assert chunks


    # =========================================================
    # Show available chunks
    # =========================================================

    print(
        "\nAVAILABLE CHUNKS"
    )

    print(
        "========================================"
    )

    for i, c in enumerate(
        chunks
    ):
        print(
            i,
            c.pages,
            c.text[:120]
            .replace(
                "\n",
                " ",
            ),
        )


    # =========================================================
    # Select one requirement-heavy chunk
    # =========================================================
    #
    # Chunk 6 currently contains requirements starting
    # around R066 and spans pages 11-13.
    #
    # This is ONLY benchmark/test code.
    # It is not product logic.
    # =========================================================

    BENCHMARK_CHUNK_INDEX = 6

    assert (
        BENCHMARK_CHUNK_INDEX
        < len(chunks)
    )

    chunk = chunks[
        BENCHMARK_CHUNK_INDEX
    ]


    # =========================================================
    # Print benchmark chunk
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "TEST CHUNK"
    )

    print(
        "Index:",
        BENCHMARK_CHUNK_INDEX,
    )

    print(
        "Pages:",
        chunk.pages,
    )

    print(
        "Characters:",
        len(
            chunk.text
        ),
    )

    print(
        "\nPreview:"
    )

    print(
        chunk.text[:1000]
    )


    # =========================================================
    # Router
    # =========================================================

    router = LLMRouter()


    # =========================================================
    # Local provider
    # =========================================================

    local_llm = router.fast(
        sensitivity=(
            DataSensitivity.PUBLIC
        ),
        allow_external=False,
    )

    assert (
        local_llm.is_external
        is False
    )

    local_extractor = (
        RequirementExtractor(
            llm=local_llm
        )
    )


    # =========================================================
    # API provider
    # =========================================================

    api_llm = router.fast(
        sensitivity=(
            DataSensitivity.PUBLIC
        ),
        allow_external=True,
    )

    assert (
        api_llm.is_external
        is True
    )

    api_extractor = (
        RequirementExtractor(
            llm=api_llm
        )
    )


    # =========================================================
    # Run local extraction
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "RUNNING LOCAL MODEL..."
    )

    local_start = (
        time.perf_counter()
    )

    local_results = (
        local_extractor.extract(
            chunk
        )
    )

    local_time = (
        time.perf_counter()
        - local_start
    )


    # =========================================================
    # Run API extraction
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "RUNNING API MODEL..."
    )

    api_start = (
        time.perf_counter()
    )

    api_results = (
        api_extractor.extract(
            chunk
        )
    )

    api_time = (
        time.perf_counter()
        - api_start
    )


    # =========================================================
    # Print local results
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "LOCAL RESULTS"
    )

    print(
        "Provider:",
        local_llm.provider_name,
    )

    print(
        "Model:",
        local_llm.model_name,
    )

    print(
        "External:",
        local_llm.is_external,
    )

    print(
        "Time:",
        round(
            local_time,
            2,
        ),
        "seconds",
    )

    print(
        "Requirements:",
        len(
            local_results
        ),
    )


    for index, requirement in enumerate(
        local_results,
        start=1,
    ):

        print(
            "\n"
            f"[{index}]"
        )

        print(
            "ID:",
            requirement.requirement_id,
        )

        print(
            "Type:",
            requirement
            .requirement_type
            .value,
        )

        print(
            "Category:",
            requirement
            .category
            .value,
        )

        print(
            "Title:",
            requirement.title,
        )

        print(
            "Description:",
            requirement.description,
        )

        if (
            requirement
            .required_document
        ):
            print(
                "Required document:",
                requirement
                .required_document,
            )

        if (
            requirement.condition
        ):
            print(
                "Condition:",
                requirement
                .condition,
            )

        for source in (
            requirement.sources
        ):
            print(
                "Evidence:",
                source.quote,
            )

            print(
                "Page:",
                source.page,
            )

            print(
                "Block IDs:",
                source.block_ids,
            )


    # =========================================================
    # Print API results
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "API RESULTS"
    )

    print(
        "Provider:",
        api_llm.provider_name,
    )

    print(
        "Model:",
        api_llm.model_name,
    )

    print(
        "External:",
        api_llm.is_external,
    )

    print(
        "Time:",
        round(
            api_time,
            2,
        ),
        "seconds",
    )

    print(
        "Requirements:",
        len(
            api_results
        ),
    )


    for index, requirement in enumerate(
        api_results,
        start=1,
    ):

        print(
            "\n"
            f"[{index}]"
        )

        print(
            "ID:",
            requirement.requirement_id,
        )

        print(
            "Type:",
            requirement
            .requirement_type
            .value,
        )

        print(
            "Category:",
            requirement
            .category
            .value,
        )

        print(
            "Title:",
            requirement.title,
        )

        print(
            "Description:",
            requirement.description,
        )

        if (
            requirement
            .required_document
        ):
            print(
                "Required document:",
                requirement
                .required_document,
            )

        if (
            requirement.condition
        ):
            print(
                "Condition:",
                requirement
                .condition,
            )

        for source in (
            requirement.sources
        ):
            print(
                "Evidence:",
                source.quote,
            )

            print(
                "Page:",
                source.page,
            )

            print(
                "Block IDs:",
                source.block_ids,
            )


    # =========================================================
    # Comparison summary
    # =========================================================

    print(
        "\n"
        "========================================"
    )

    print(
        "COMPARISON"
    )

    print(
        "Local time:",
        round(
            local_time,
            2,
        ),
        "seconds",
    )

    print(
        "API time:",
        round(
            api_time,
            2,
        ),
        "seconds",
    )

    print(
        "Local requirements:",
        len(
            local_results
        ),
    )

    print(
        "API requirements:",
        len(
            api_results
        ),
    )


    if api_time > 0:

        speed_ratio = (
            local_time
            / api_time
        )

        print(
            "API speed ratio:",
            round(
                speed_ratio,
                2,
            ),
            "x",
        )


    # =========================================================
    # ID comparison
    # =========================================================

    local_ids = [
        requirement.requirement_id
        for requirement
        in local_results
    ]

    api_ids = [
        requirement.requirement_id
        for requirement
        in api_results
    ]


    print(
        "\nLocal IDs:"
    )

    print(
        local_ids
    )

    print(
        "\nAPI IDs:"
    )

    print(
        api_ids
    )


    print(
        "\n"
        "========================================"
    )

    print(
        "REQUIREMENT MODEL BENCHMARK OK"
    )


if __name__ == "__main__":
    main()
