# app/documents/cache.py

import hashlib
from pathlib import Path

from app.core.config import settings
from app.documents.models import (
    ParsedDocument,
)


class DocumentCache:

    def __init__(
        self,
        cache_dir: str | Path | None = None,
    ):

        self.cache_dir = Path(
            cache_dir
            or settings.document_cache_dir
        )

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    # =====================================================
    # Hashing
    # =====================================================

    @staticmethod
    def calculate_file_hash(
        path: str | Path,
    ) -> str:

        path = Path(path)

        digest = hashlib.sha256()

        with path.open(
            "rb"
        ) as file:

            while True:

                chunk = file.read(
                    1024 * 1024
                )

                if not chunk:
                    break

                digest.update(
                    chunk
                )

        return digest.hexdigest()

    # =====================================================
    # Cache location
    # =====================================================

    def _cache_path(
        self,
        file_hash: str,
    ) -> Path:

        parser_version = (
            settings
            .document_parser_version
        )

        filename = (
            f"{file_hash}"
            f"_v{parser_version}.json"
        )

        return (
            self.cache_dir
            / filename
        )

    # =====================================================
    # Read
    # =====================================================

    def get(
        self,
        file_hash: str,
    ) -> ParsedDocument | None:

        cache_path = (
            self._cache_path(
                file_hash
            )
        )

        if not cache_path.exists():
            return None

        try:

            content = (
                cache_path.read_text(
                    encoding="utf-8"
                )
            )

            return (
                ParsedDocument
                .model_validate_json(
                    content
                )
            )

        except Exception:
            # Corrupted/stale cache should never stop
            # document processing.
            return None

    # =====================================================
    # Write
    # =====================================================

    def put(
        self,
        document: ParsedDocument,
    ) -> None:

        if not document.file_hash:
            return

        cache_path = (
            self._cache_path(
                document.file_hash
            )
        )

        temporary_path = (
            cache_path.with_suffix(
                ".tmp"
            )
        )

        temporary_path.write_text(
            document.model_dump_json(
                indent=2
            ),
            encoding="utf-8",
        )

        temporary_path.replace(
            cache_path
        )

    # =====================================================
    # Convenience
    # =====================================================

    def get_for_file(
        self,
        path: str | Path,
    ) -> ParsedDocument | None:

        digest = (
            self.calculate_file_hash(
                path
            )
        )

        return self.get(
            digest
        )