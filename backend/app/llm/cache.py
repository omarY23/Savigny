# app/llm/cache.py

import hashlib
import json
from pathlib import Path
from typing import Type, TypeVar

from pydantic import BaseModel

from app.core.config import settings


T = TypeVar(
    "T",
    bound=BaseModel,
)


class LLMCache:

    def __init__(
        self,
        cache_dir: str | None = None,
    ):
        self.cache_dir = Path(
            cache_dir
            or settings.llm_cache_dir
        )

        self.cache_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def make_key(
        *,
        provider_name: str,
        model_name: str,
        system: str,
        prompt: str,
        schema: type[BaseModel],
        strict_schema: bool,
    ) -> str:
        """
        Cache key over everything that determines the
        output. The full JSON schema is included (not just
        the class name) so a changed schema never returns
        a stale cached answer that happens to validate.
        """

        payload = {
            "provider": provider_name,
            "model": model_name,
            "system": system,
            "prompt": prompt,
            "schema_name": schema.__name__,
            "schema": schema.model_json_schema(),
            "strict_schema": strict_schema,
            "temperature": settings.llm_temperature,
            "max_output_tokens": (
                settings.llm_max_output_tokens
            ),
        }

        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
        )

        return hashlib.sha256(
            serialized.encode("utf-8")
        ).hexdigest()

    def _path(
        self,
        key: str,
    ) -> Path:

        return (
            self.cache_dir
            / f"{key}.json"
        )

    def get(
        self,
        *,
        key: str,
        schema: Type[T],
    ) -> T | None:

        path = self._path(
            key
        )

        if not path.exists():
            return None

        try:
            content = path.read_text(
                encoding="utf-8"
            )

            return schema.model_validate_json(
                content
            )

        except Exception:
            return None

    def put(
        self,
        *,
        key: str,
        value: BaseModel,
    ) -> None:

        path = self._path(
            key
        )

        temporary = path.with_suffix(
            ".tmp"
        )

        temporary.write_text(
            value.model_dump_json(
                indent=2
            ),
            encoding="utf-8",
        )

        temporary.replace(
            path
        )