"""One place for every setting. Everything else imports `get_settings()`.

Values come from environment variables first, then from the `.env` file in the
repo root. See `.env.example` for the full list.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",  # .env may hold vars for other tools; don't fail on them
    )

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    model_main: str = "gpt-oss:20b-cloud"
    model_local: str = "qwen3:4b"
    model_judge: str = "gpt-oss:120b-cloud"
    model_embed: str = "mxbai-embed-large"
    local_reasoning: bool | None = False

    # Dummy mode (skip Ollama entirely; returns canned responses)
    use_dummy_model: bool = False

    # Langfuse
    langfuse_base_url: str = "http://localhost:3000"
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    tracing_enabled: bool = True

    @property
    def langfuse_configured(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
