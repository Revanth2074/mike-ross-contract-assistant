"""
Multi-provider LLM client (OpenAI-compatible /chat/completions).

Provider chain (in priority order):
  1. NVIDIA Build / NIM — Meta Llama 3.1 8B Instruct
  2. Groq, Gemini, and Mistral — optional alternative providers

All three providers expose an OpenAI-compatible /chat/completions endpoint,
so the HTTP call shape is identical across the chain — only the base URL and
API key differ per provider.

Retry / fallback logic (inherited from the original pattern):
  - JSON parse failures  → retry same model up to MAX_JSON_RETRIES (3), with a
                           correction note appended to the user prompt.
  - Transport / auth / HTTP errors → skip immediately to the next provider.
  - If every provider in the chain is exhausted → raise LLMCallError.
"""
import json
import logging
from typing import Any, Dict, List, Optional, Tuple

import httpx

from app.config import get_settings

logger = logging.getLogger("mike_ross.llm")

MAX_JSON_RETRIES = 3


class LLMCallError(Exception):
    pass


def _strip_json_fence(text: str) -> str:
    """Remove ```json ... ``` fences and <think>...</think> blocks that some
    models include despite instructions (e.g. Qwen chain-of-thought output)."""
    text = text.strip()
    # Strip <think>...</think> reasoning blocks (Qwen, DeepSeek-R1, etc.)
    import re
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    # Strip ```json ... ``` markdown fences
    if text.startswith("```"):
        text = text.split("```", 2)[1] if text.count("```") >= 2 else text.strip("`")
        text = text[4:] if text.lower().startswith("json") else text
    return text.strip()


def _provider_for(model_id: str) -> Tuple[str, str, str]:
    """Return (provider_label, base_url, api_key) for a given model ID.

    Model IDs are matched by prefix so the caller never has to know which
    provider owns which model.  Falls back to Groq for unrecognised IDs so
    that user-supplied custom model IDs still work if they're on Groq.
    """
    settings = get_settings()
    mid = model_id.lower()

    # NVIDIA Build / NIM models — served via NVIDIA's OpenAI-compatible endpoint.
    # Keep this before the legacy provider checks: namespaced IDs such as
    # meta/llama-3.1-8b-instruct are NVIDIA Build catalog IDs.
    if mid.startswith(("meta/", "nvidia/", "openai/")):
        if not settings.NVIDIA_API_KEY:
            raise LLMCallError(
                "NVIDIA_API_KEY is not set. Add it to backend/.env — "
                "get a key at https://build.nvidia.com"
            )
        return ("NVIDIA", settings.NVIDIA_BASE_URL, settings.NVIDIA_API_KEY)

    # Gemini family — served via Google's OpenAI-compat endpoint
    if mid.startswith("gemini"):
        if not settings.GEMINI_API_KEY:
            raise LLMCallError(
                "GEMINI_API_KEY is not set. Add it to backend/.env — "
                "get a key at https://aistudio.google.com/app/apikey"
            )
        return ("Gemini", settings.GEMINI_BASE_URL, settings.GEMINI_API_KEY)

    # Mistral family — served via Mistral's OpenAI-compat endpoint
    if mid.startswith("mistral") or mid.startswith("open-mistral") or mid.startswith("open-mixtral"):
        if not settings.MISTRAL_API_KEY:
            raise LLMCallError(
                "MISTRAL_API_KEY is not set. Add it to backend/.env — "
                "get a key at https://console.mistral.ai/api-keys"
            )
        return ("Mistral", settings.MISTRAL_BASE_URL, settings.MISTRAL_API_KEY)

    # Default: Groq
    if not settings.GROQ_API_KEY:
        raise LLMCallError(
            "GROQ_API_KEY is not set. Add it to backend/.env — "
            "get a free key at https://console.groq.com/keys"
        )
    return ("Groq", settings.GROQ_BASE_URL, settings.GROQ_API_KEY)


def _single_call(
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
    max_tokens: int,
) -> str:
    provider_label, base_url, api_key = _provider_for(model)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload: Dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    # Qwen3 models on Groq expose a thinking mode that emits <think>...</think>
    # blocks, which can consume the entire token budget before the JSON answer.
    # Disable it explicitly so we always get a direct JSON response.
    if "qwen" in model.lower() and provider_label == "Groq":
        payload["thinking"] = {"type": "disabled"}

    logger.debug("LLM call → provider=%s model=%s", provider_label, model)

    with httpx.Client(timeout=90.0) as client:
        resp = client.post(f"{base_url}/chat/completions", headers=headers, json=payload)

    if resp.status_code >= 400:
        raise LLMCallError(
            f"[{provider_label}] {model} returned HTTP {resp.status_code}: {resp.text[:300]}"
        )

    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise LLMCallError(
            f"[{provider_label}] {model} returned an unexpected payload shape: {exc}"
        ) from exc


def call_json_llm(
    system_prompt: str,
    user_prompt: str,
    model: Optional[str] = None,
    temperature: float = 0.1,
    max_tokens: int = 2000,
) -> Dict[str, Any]:
    """Call the provider chain and return parsed JSON.

    Chain order: [requested_model (or DEFAULT_MODEL)] + [fallback models from
    settings, deduped].  Raises LLMCallError only when every model in the
    chain is exhausted.
    """
    settings = get_settings()
    primary = model or settings.DEFAULT_MODEL
    chain: List[str] = [primary] + [
        m for m in settings.fallback_models if m != primary
    ]

    last_error: Optional[Exception] = None
    for candidate_model in chain:
        correction_note = ""
        for attempt in range(1, MAX_JSON_RETRIES + 1):
            try:
                effective_user_prompt = user_prompt + correction_note
                raw = _single_call(
                    candidate_model, system_prompt, effective_user_prompt, temperature, max_tokens
                )
                cleaned = _strip_json_fence(raw)
                return {**json.loads(cleaned), "_model_used": candidate_model}
            except json.JSONDecodeError as exc:
                logger.warning(
                    "JSON parse failed on %s attempt %d: %s", candidate_model, attempt, exc
                )
                correction_note = (
                    "\n\nYour last response was not valid JSON. "
                    "Respond again with ONLY a single valid JSON object, "
                    "no markdown fences, no commentary."
                )
                last_error = exc
            except LLMCallError as exc:
                logger.warning("Call failed on %s: %s", candidate_model, exc)
                last_error = exc
                break  # transport/auth error — skip to next provider immediately

    raise LLMCallError(
        f"All models in the fallback chain failed. Last error: {last_error}"
    )
