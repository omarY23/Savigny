# tests/documents/test_inspector.py

from app.documents.inspector import (
    DocumentInspector,
)

# Live document script: run with
#     python -m tests.documents.test_inspector
# It defines no pytest tests, so collecting it never
# parses sample documents.


def main() -> None:


    path = "data/sample_tender.pdf"

    inspector = (
        DocumentInspector()
    )

    result = inspector.inspect(
        path
    )


    print(
        "\nPages:",
        result.page_count,
    )

    print(
        "Native pages:",
        result.native_text_pages,
    )

    print(
        "Low-text pages:",
        result.low_text_pages,
    )

    print(
        "Native ratio:",
        round(
            result.native_text_ratio,
            3,
        ),
    )

    print(
        "Average chars/page:",
        round(
            result.average_chars_per_page,
            1,
        ),
    )

    print(
        "Likely scanned:",
        result.likely_scanned,
    )

    print(
        "Fast path suitable:",
        result.fast_path_suitable,
    )


    assert (
        result.page_count
        > 0
    )

    print(
        "\nDOCUMENT INSPECTOR OK"
    )


if __name__ == "__main__":
    main()
