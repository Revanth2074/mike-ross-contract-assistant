"""
Local embedding model — no API calls, no cost, no rate limit. Backs the
pgvector RAG layer for both the precedent/template library and the
internal risk playbook.
"""
from functools import lru_cache
from typing import List

from sentence_transformers import SentenceTransformer

from app.config import get_settings

settings = get_settings()


@lru_cache
def _model() -> SentenceTransformer:
    # transformers ≥4.50 with sentence-transformers ≥3.x can load weights as
    # meta tensors (lazy/deferred placement via accelerate-style device_map).
    # When SentenceTransformer then calls .to(device) on them it raises:
    #   "Cannot copy out of meta tensor; use torch.nn.Module.to_empty()"
    # Fix: pass model_kwargs to disable device_map and force eager float32
    # materialisation on CPU before any .to() call is attempted.
    import torch
    return SentenceTransformer(
        settings.EMBEDDING_MODEL,
        device="cpu",
        model_kwargs={"device_map": None, "dtype": torch.float32},
    )


def embed(texts: List[str]) -> List[List[float]]:
    if not texts:
        return []
    vectors = _model().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [v.tolist() for v in vectors]


def embed_one(text: str) -> List[float]:
    return embed([text])[0]
