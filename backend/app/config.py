"""
Central configuration. Everything is read from environment variables
(see .env.example) via pydantic-settings so there is exactly one source
of truth for model names, DB URL, and RAG parameters.

Provider chain:
  1. Groq          — llama-3.3-70b-versatile  (primary, fast, reliable JSON mode)
  2. Gemini 2.5 Flash                          (fallback #1, long-context)
  3. Mistral Large                             (fallback #2, deep reserve)
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "Mike Ross Contract Review Assistant"

    # --- Groq (primary LLM provider) ---
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # --- Gemini (fallback #1, Google OpenAI-compat endpoint) ---
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"

    # --- Mistral (fallback #2) ---
    MISTRAL_API_KEY: str = ""
    MISTRAL_BASE_URL: str = "https://api.mistral.ai/v1"

    # --- Model selection ---
    DEFAULT_MODEL: str = "qwen/qwen3.6-27b"
    DEFAULT_FALLBACK_MODELS: str = "gemini-3-flash-preview,mistral-large-latest"

    # --- Database ---
    DATABASE_URL: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/mike_ross"

    # --- Embeddings ---
    EMBEDDING_MODEL: str = "BAAI/bge-small-en-v1.5"
    EMBEDDING_DIM: int = 384

    # --- App behavior ---
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    MAX_UPLOAD_MB: int = 15
    RAG_TOP_K: int = 4
    LOG_LEVEL: str = "INFO"

    @property
    def fallback_models(self) -> List[str]:
        return [m.strip() for m in self.DEFAULT_FALLBACK_MODELS.split(",") if m.strip()]

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def available_models(self) -> List[dict]:
        """
        Curated model list surfaced in the frontend's model selector.

        Groq — llama-3.3-70b-versatile is the default: fast, reliable JSON
        mode, and 1 000 RPD gives enough headroom to run the full 15-sample
        evaluation pass without rationing calls.

        Fallback #1 — Gemini 2.5 Flash: kicks in if Groq rate-limits mid-run;
        also the better choice for the metadata/summary calls given its long
        context window.

        Fallback #2 — Mistral Large: deep reserve tank (1B tokens/month) for
        heavy iteration and testing cycles.
        """
        return [
            {
                "id": "qwen/qwen3.6-27b",
                "label": "Qwen 3.6 27B (Groq · default)",
                "is_default": True,
            },
            {
                "id": "gemini-3-flash-preview",
                "label": "Gemini 3 Flash (Google · fallback #1, long-context)",
                "is_default": False,
            },
            {
                "id": "mistral-large-latest",
                "label": "Mistral Large (Mistral · fallback #2, reserve)",
                "is_default": False,
            },
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
