# app/core/config.py

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):

    # =========================================================
    # LLM
    # =========================================================

    llm_default_provider: str = "ollama"

    # Local Ollama
    ollama_base_url: str = "http://localhost:11434"

    ollama_fast_model: str = "qwen2.5:3b"
    # The smallest model that follows the extraction schemas is the
    # default for both roles; raise OLLAMA_STRONG_MODEL (e.g.
    # qwen2.5:7b) for better artifact review on stronger hardware.
    ollama_strong_model: str = "qwen2.5:3b"

    # Shared generation defaults
    llm_temperature: float = 0.0
    llm_context_size: int = 8192
    llm_max_output_tokens: int = 8192

    # Number of retries AFTER the initial attempt.
    llm_max_retries: int = 1

    llm_cache_enabled: bool = True
    llm_cache_dir: str = "data/cache/llm"

    # Never log prompts, model output or provider error
    # bodies unless explicitly enabled for local debugging:
    # they contain confidential tender/bidder content.
    llm_log_content: bool = False
    # =========================================================
    # External LLM API
    # =========================================================

    # Keep external use disabled by default.
    external_llm_enabled: bool = False

    external_llm_provider: str | None = None
    external_llm_api_key: str | None = None

    external_fast_model: str | None = None
    external_strong_model: str | None = None

    # Document analysis may use an external provider only when BOTH are
    # set: the opt-in, and a sensitivity ceiling at or above the data's
    # level (tender and bid documents are "confidential").
    # Output budget per external request. Providers such as Groq count the
    # reserved budget against tokens-per-minute limits, so keep it modest.
    external_max_output_tokens: int = 4096

    # gpt-oss models spend hidden reasoning tokens; "low" keeps extraction
    # fast and within rate limits. Ignored for other models.
    external_reasoning_effort: str = "low"

    # Total time one request may wait on rate limits (HTTP 429).
    external_rate_limit_wait_seconds: float = 300.0
    # Local conservative pacing, independent of provider quota enforcement.
    # Zero disables each control. Per-run cap uses estimated input + max output.
    external_tokens_per_minute: int = Field(default=0, ge=0)
    external_min_request_interval_seconds: float = Field(default=0.0, ge=0)
    external_run_token_budget: int = Field(default=0, ge=0)
    external_connect_retries: int = Field(default=3, ge=0, le=10)
    external_connect_retry_delay_seconds: float = Field(default=1.0, ge=0, le=60)

    llm_allow_external: bool = False
    llm_external_max_sensitivity: str = "public"

    # =========================================================
    # Environment
    # =========================================================

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # =========================================================
    # GROQ API
    # =========================================================

    groq_enabled: bool = False

    groq_api_key: str | None = None

    groq_base_url: str = (
        "https://api.groq.com/openai/v1"
    )

    groq_fast_model: str = (
        "openai/gpt-oss-20b"
    )

    groq_strong_model: str = (
        "openai/gpt-oss-120b"
    )

    # =========================================================
    # DOCUMENT PROCESSING
    # =========================================================

    document_cache_enabled: bool = True

    document_cache_dir: str = "data/cache/documents"

    # Increment this whenever parsing behavior changes
    # significantly so stale parsed documents are not reused.
    # v2: Docling blocks carry real page provenance.
    document_parser_version: str = "3"

    # Native PDF inspection
    document_min_native_chars_per_page: int = 80

    # Fraction of pages that must contain usable native text
    # before we use the fast PyMuPDF path.
    document_native_text_ratio_threshold: float = 0.80

    # Structural chunking
    document_chunk_max_chars: int = 2000

    document_chunk_overlap_chars: int = 150


settings = Settings()
