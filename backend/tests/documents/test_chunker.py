# tests/documents/test_chunker.py

from app.documents.parser import (
    DocumentParser,
)

from app.documents.chunking import (
    StructuralChunker,
)

# Live document script: run with
#     python -m tests.documents.test_chunker
# It defines no pytest tests, so collecting it never
# parses sample documents.


def main() -> None:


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


    print(
        "\nBlocks:",
        len(
            document.blocks
        ),
    )

    print(
        "Chunks:",
        len(
            chunks
        ),
    )


    for index, chunk in enumerate(
        chunks[:10],
        start=1,
    ):

        print(
            f"\n--- CHUNK {index} ---"
        )

        print(
            "Pages:",
            chunk.pages,
        )

        print(
            "Blocks:",
            len(
                chunk.block_ids
            ),
        )

        print(
            "Chars:",
            len(
                chunk.text
            ),
        )

        print(
            chunk.text[:500]
        )


    assert (
        len(chunks)
        > 0
    )

    assert all(
        chunk.text.strip()
        for chunk in chunks
    )


    print(
        "\nSTRUCTURAL CHUNKER OK"
    )


if __name__ == "__main__":
    main()
