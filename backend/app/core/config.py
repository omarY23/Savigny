from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Tender Intelligence Engine"

    data_dir: Path = Path("data")

    ollama_host: str = "http://localhost:11434"
    ollama_fast_model: str = "qwen2.5:3b-instruct"
    ollama_strong_model: str = "qwen2.5:7b"

    retrieval_top_k: int = 5

settings = Settings()

settings.data_dir.mkdir(
    parents=True,
    exist_ok=True,
)