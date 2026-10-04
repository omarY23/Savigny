# app/documents/inspector.py

from pathlib import Path

import pymupdf
from pydantic import BaseModel, Field

from app.core.config import settings


class PageInspection(BaseModel):
    page: int

    native_char_count: int

    has_native_text: bool

    image_count: int

    block_count: int


class DocumentInspection(BaseModel):
    path: str

    page_count: int

    native_text_pages: int

    low_text_pages: int

    native_text_ratio: float

    average_chars_per_page: float

    total_native_chars: int

    likely_scanned: bool

    fast_path_suitable: bool

    pages: list[PageInspection] = Field(
        default_factory=list
    )


class DocumentInspector:

    def inspect(
        self,
        path: str | Path,
    ) -> DocumentInspection:

        path = Path(path)

        pdf = pymupdf.open(
            str(path)
        )

        page_count = len(pdf)

        page_results: list[
            PageInspection
        ] = []

        total_chars = 0
        native_pages = 0

        threshold = (
            settings
            .document_min_native_chars_per_page
        )

        try:

            for page_number, page in enumerate(
                pdf,
                start=1,
            ):

                text = page.get_text(
                    "text"
                ).strip()

                char_count = len(
                    text
                )

                total_chars += char_count

                has_native_text = (
                    char_count >= threshold
                )

                if has_native_text:
                    native_pages += 1

                image_count = len(
                    page.get_images(
                        full=True
                    )
                )

                block_count = len(
                    page.get_text(
                        "blocks"
                    )
                )

                page_results.append(
                    PageInspection(
                        page=page_number,
                        native_char_count=(
                            char_count
                        ),
                        has_native_text=(
                            has_native_text
                        ),
                        image_count=(
                            image_count
                        ),
                        block_count=(
                            block_count
                        ),
                    )
                )

        finally:
            pdf.close()

        if page_count:

            native_ratio = (
                native_pages
                / page_count
            )

            average_chars = (
                total_chars
                / page_count
            )

        else:
            native_ratio = 0.0
            average_chars = 0.0

        low_text_pages = (
            page_count
            - native_pages
        )

        likely_scanned = (
            page_count > 0
            and native_ratio < 0.20
        )

        fast_path_suitable = (
            native_ratio
            >= settings
            .document_native_text_ratio_threshold
        )

        return DocumentInspection(
            path=str(path),
            page_count=page_count,
            native_text_pages=(
                native_pages
            ),
            low_text_pages=(
                low_text_pages
            ),
            native_text_ratio=(
                native_ratio
            ),
            average_chars_per_page=(
                average_chars
            ),
            total_native_chars=(
                total_chars
            ),
            likely_scanned=(
                likely_scanned
            ),
            fast_path_suitable=(
                fast_path_suitable
            ),
            pages=page_results,
        )