"""
Central configuration. Everything is read from environment variables
(see .env.example) via pydantic-settings so there is exactly one source
of truth for model names, DB URL, and RAG parameters.

Provider chain:
  1. NVIDIA Build — Meta Llama 3.1 8B Instruct (primary)
  2. Groq, Gemini, and Mistral (optional alternatives)
"""
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "Mike Ross Contract Review Assistant"

    # --- NVIDIA Build / NIM (primary, OpenAI-compatible endpoint) ---
    NVIDIA_API_KEY: str = ""
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"

    # --- Groq (optional alternate provider) ---
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

    # --- Gemini (fallback #1, Google OpenAI-compat endpoint) ---
    GEMINI_API_KEY: str = ""
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"

    # --- Mistral (fallback #2) ---
    MISTRAL_API_KEY: str = ""
    MISTRAL_BASE_URL: str = "https://api.mistral.ai/v1"

    # --- Model selection ---
    DEFAULT_MODEL: str = "meta/llama-3.1-8b-instruct"
    DEFAULT_FALLBACK_MODELS: str = "meta/llama-3.3-70b-instruct,nvidia/llama-3.3-nemotron-super-49b-v1.5"

    # --- Database ---
    # SQLite keeps the local demo self-contained. Set DATABASE_URL to a
    # PostgreSQL URL when deploying to a shared environment.
    DATABASE_URL: str = "sqlite:///./mike_ross.db"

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

        The selected models are all available from the NVIDIA Build API, so one
        NVIDIA_API_KEY can run the whole fallback chain.
        """
        return [
            {
                "id": "meta/llama-3.1-8b-instruct",
                "label": "Llama 3.1 8B (NVIDIA · default)",
                "is_default": True,
            },
            {
                "id": "meta/llama-3.3-70b-instruct",
                "label": "Llama 3.3 70B (NVIDIA · fallback #1)",
                "is_default": False,
            },
            {
                "id": "nvidia/llama-3.3-nemotron-super-49b-v1.5",
                "label": "Llama 3.3 Nemotron 49B (NVIDIA · fallback #2)",
                "is_default": False,
            },
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
