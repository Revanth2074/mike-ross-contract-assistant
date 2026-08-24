"""
Local embedding model — no API calls, no cost, no rate limit. Backs the
embedding-backed RAG layer for both the precedent/template library and the
internal risk playbook.
"""
from functools import lru_cache
from threading import Lock
from typing import List

from sentence_transformers import SentenceTransformer

from app.config import get_settings

settings = get_settings()
_MODEL_INSTANCE: SentenceTransformer | None = None
_MODEL_LOCK = Lock()


@lru_cache
def _model() -> SentenceTransformer:
    """Load one CPU embedding model, safely shared by parallel graph nodes."""
    global _MODEL_INSTANCE
    if _MODEL_INSTANCE is None:
        with _MODEL_LOCK:
            if _MODEL_INSTANCE is None:
                # Passing model kwargs that alter the loader's device placement
                # can leave parameters as meta tensors on Windows. Let the
                # supported SentenceTransformer CPU path materialize weights.
                _MODEL_INSTANCE = SentenceTransformer(settings.EMBEDDING_MODEL, device="cpu")
    return _MODEL_INSTANCE


def embed(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    vectors = _model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vectors]


def embed_one(text: str) -> List[float]:
    return embed([text])[0]
