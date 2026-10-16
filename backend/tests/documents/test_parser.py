# tests/documents/test_parser.py

import time

from app.documents.parser import (
    DocumentParser,
)

# Live document script: run with
#     python -m tests.documents.test_parser
# It defines no pytest tests, so collecting it never
# parses sample documents.


def main() -> None:


    path = "data/sample_tender.pdf"

    parser = DocumentParser(
        use_cache=True
    )


    start = time.perf_counter()

    document = parser.parse(
        path
    )

    elapsed = (
        time.perf_counter()
        - start
    )


    print(
        "\nFilename:",
        document.filename,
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
        "Characters:",
        len(
            document.text
        ),
    )

    print(
        "Time:",
        round(
            elapsed,
            3,
        ),
        "seconds",
    )


    print(
        "\n--- TEXT PREVIEW ---\n"
    )

    print(
        document.text[:2000]
    )


    assert document.page_count > 0

    assert len(document.blocks) > 0

    assert document.text.strip()


    print(
        "\nDOCUMENT PARSER OK"
    )


if __name__ == "__main__":
    main()
