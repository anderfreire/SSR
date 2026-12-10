"""Typed application settings loaded from environment variables."""

from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global configuration for SSR-EC pipelines and simulation."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    project_root: Path = Path(__file__).resolve().parents[2]
    data_raw_dir: Path = project_root / "data" / "raw"
    data_silver_dir: Path = project_root / "data" / "silver"
    data_gold_dir: Path = project_root / "data" / "gold"

    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    llm_provider: Literal["groq", "gemini", "openai"] = "groq"
    llm_model: str = "llama-3.1-8b-instant"
    ssr_seed: int = 42

    groq_api_key: str | None = None
    gemini_api_key: str | None = None
    openai_api_key: str | None = None

    def resolve_llm_endpoint(self) -> tuple[str, str]:
        """Return (base_url, api_key) for the configured LLM provider."""
        if self.llm_provider == "groq":
            if not self.groq_api_key:
                raise ValueError("GROQ_API_KEY is missing in .env")
            return "https://api.groq.com/openai/v1/chat/completions", self.groq_api_key
        if self.llm_provider == "gemini":
            if not self.gemini_api_key:
                raise ValueError("GEMINI_API_KEY is missing in .env")
            return (
                "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
                self.gemini_api_key,
            )
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY is missing in .env")
        return "https://api.openai.com/v1/chat/completions", self.openai_api_key


settings = Settings()
