# tests/product/test_analyzer.py

import time

from app.documents import (
    DocumentParser,
)

from app.llm import (
    DataSensitivity,
    LLMRouter,
)

from app.product import (
    TenderAnalyzer,
)

# Live LLM script: run with
#     python -m tests.product.test_analyzer
# It defines no pytest tests, so collecting it never
# calls an LLM.


def main() -> None:


    # =========================================================
    # Infrastructure
    # =========================================================

    parser = DocumentParser(
        use_cache=True
    )

    router = LLMRouter()


    # =========================================================
    # Product
    # =========================================================

    analyzer = TenderAnalyzer(
        llm_router=router,
        sensitivity=(
            DataSensitivity.CONFIDENTIAL
        ),
    )


    # =========================================================
    # Parse
    # =========================================================

    start = time.perf_counter()

    document = parser.parse(
        "data/sample_tender.pdf"
    )

    parsing_time = (
        time.perf_counter()
        - start
    )


    print(
        "\nDOCUMENT"
    )

    print(
        "Parser:",
        document.metadata.get(
            "selected_parser"
        ),
    )

    print(
        "Cache hit:",
        document.metadata.get(
            "cache_hit"
        ),
    )

    print(
        "Pages:",
        document.page_count,
    )

    print(
        "Blocks:",
        len(
            document.blocks
        ),
    )

    print(
        "Parsing time:",
        round(
            parsing_time,
            3,
        ),
        "seconds",
    )


    # =========================================================
    # Analyze
    # =========================================================

    start = time.perf_counter()

    analysis = analyzer.analyze(
        document
    )

    analysis_time = (
        time.perf_counter()
        - start
    )


    # =========================================================
    # Summary
    # =========================================================

    print(
        "\nANALYSIS"
    )

    print(
        "Requirements:",
        len(
            analysis.requirements
        ),
    )

    print(
        "Deadlines:",
        len(
            analysis.deadlines
        ),
    )

    print(
        "Artifacts:",
        len(
            analysis.artifacts
        ),
    )

    print(
        "Compliance checks:",
        len(
            analysis.compliance_checks
        ),
    )

    print(
        "Analysis time:",
        round(
            analysis_time,
            3,
        ),
        "seconds",
    )


    # =========================================================
    # Requirements preview
    # =========================================================

    print(
        "\n--- REQUIREMENTS PREVIEW ---"
    )

    for requirement in (
        analysis.requirements[:10]
    ):

        print(
            requirement.requirement_id,
            "|",
            requirement.title,
        )


    # =========================================================
    # Deadline preview
    # =========================================================

    print(
        "\n--- DEADLINES PREVIEW ---"
    )

    for deadline in (
        analysis.deadlines[:10]
    ):

        print(
            deadline.temporal_kind,
            "|",
            deadline.title,
            "|",
            deadline
            .raw_temporal_expression,
        )


    # =========================================================
    # Artifact preview
    # =========================================================

    print(
        "\n--- ARTIFACT PREVIEW ---"
    )

    for artifact in (
        analysis.artifacts[:20]
    ):

        print(
            artifact.artifact_id,
            "|",
            artifact.artifact_type,
            "|",
            artifact.delivery_stage,
            "|",
            artifact.name,
        )


    # =========================================================
    # Basic sanity
    # =========================================================

    assert document.text.strip()

    assert (
        len(analysis.requirements)
        > 0
    )

    assert (
        len(analysis.deadlines)
        > 0
    )


    print(
        "\nFULL TENDER ANALYZER OK"
    )


if __name__ == "__main__":
    main()
