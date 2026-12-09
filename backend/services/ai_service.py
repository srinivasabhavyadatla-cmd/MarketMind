"""Centralized Groq Cloud Generative AI service for MarketMind."""

from __future__ import annotations

from collections import deque
import hashlib
import json
import logging
import re
import threading
import time
from typing import Any

from config import Settings
from utils.errors import ConfigurationError, ExternalServiceError, RateLimitError

logger = logging.getLogger("marketmind.ai")

_MODEL_CACHE: dict[str, Any] = {"models": [], "fetched_at": 0.0, "key_hash": ""}
_CACHE_TTL_SECONDS = 300.0
_AI_RATE_LOCK = threading.Lock()
_AI_CALL_TIMESTAMPS: deque[float] = deque()
_AI_TOTAL_CALLS = 0


def reset_demo_ai_quota() -> None:
    """Reset in-memory demo AI rate/quota counters (for tests or new demo session)."""
    global _AI_TOTAL_CALLS  # noqa: PLW0603
    with _AI_RATE_LOCK:
        _AI_CALL_TIMESTAMPS.clear()
        _AI_TOTAL_CALLS = 0


def _enforce_demo_ai_quota() -> None:
    """Protect Groq API quota when demo rate/total limits are configured."""
    per_min = Settings.DEMO_AI_RATE_LIMIT_PER_MIN
    total_cap = Settings.DEMO_AI_TOTAL_CAP
    if per_min <= 0 and total_cap <= 0:
        return
    now = time.monotonic()
    with _AI_RATE_LOCK:
        global _AI_TOTAL_CALLS  # noqa: PLW0603
        if total_cap > 0 and _AI_TOTAL_CALLS >= total_cap:
            raise RateLimitError(
                f"Demo AI generation cap ({total_cap} requests) reached for this demo session."
            )
        if per_min > 0:
            while _AI_CALL_TIMESTAMPS and (now - _AI_CALL_TIMESTAMPS[0]) >= 60.0:
                _AI_CALL_TIMESTAMPS.popleft()
            if len(_AI_CALL_TIMESTAMPS) >= per_min:
                raise RateLimitError(
                    f"Demo AI rate limit ({per_min}/min) reached. Please wait a moment and try again."
                )
            _AI_CALL_TIMESTAMPS.append(now)
        _AI_TOTAL_CALLS += 1

PREFERRED_MODELS_ORDER = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "llama-3.1-8b-instant",
    "meta-llama/llama-4-scout-17b-16e-instruct",
]


def _get_groq_client() -> Any:
    """Instantiate a Groq client using backend environment credentials."""
    if not Settings.is_groq_configured():
        raise ConfigurationError(
            "Groq API key is not configured. Add GROQ_API_KEY to backend/.env and restart the server."
        )
    try:
        from groq import Groq
    except ImportError as exc:
        raise ConfigurationError(
            "The 'groq' Python package is not installed. Run pip install -r requirements.txt."
        ) from exc

    return Groq(
        api_key=Settings.GROQ_API_KEY,
        timeout=Settings.GROQ_TIMEOUT_SECONDS,
        max_retries=1,
    )


def list_available_models(
    force_refresh: bool = False,
    raise_on_error: bool = False,
) -> list[str]:
    """Verify and list currently available chat models from Groq Cloud."""
    if not Settings.is_groq_configured():
        return []

    key_hash = hashlib.sha256(Settings.GROQ_API_KEY.encode("utf-8")).hexdigest()[:12]
    now = time.time()
    if (
        not force_refresh
        and _MODEL_CACHE["models"]
        and _MODEL_CACHE["key_hash"] == key_hash
        and (now - _MODEL_CACHE["fetched_at"] < _CACHE_TTL_SECONDS)
    ):
        return list(_MODEL_CACHE["models"])

    client = _get_groq_client()
    try:
        response = client.models.list()
        excluded_prefixes = ("whisper", "distil-whisper", "playai", "llama-guard", "meta-llama/llama-guard")
        models = [
            m.id
            for m in getattr(response, "data", [])
            if getattr(m, "id", "")
            and getattr(m, "active", True) is not False
            and not any(m.id.lower().startswith(p) for p in excluded_prefixes)
            and "tts" not in m.id.lower()
            and "orpheus" not in m.id.lower()
            and "guard" not in m.id.lower()
        ]
        models.sort()
        _MODEL_CACHE["models"] = models
        _MODEL_CACHE["fetched_at"] = now
        _MODEL_CACHE["key_hash"] = key_hash
        return list(models)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not fetch Groq model list: %s", type(exc).__name__)
        if raise_on_error:
            raise _translate_groq_error(exc) from exc
        return []


def resolve_model(requested_model: str | None = None) -> str:
    """Resolve and validate a Groq model against live available models."""
    candidate = (requested_model or Settings.GROQ_MODEL).strip()
    available = list_available_models()
    if not available:
        # Either API key isn't set (will fail cleanly on call) or model listing failed;
        # return candidate rather than inventing an unverified model.
        return candidate

    if candidate in available:
        return candidate

    for preferred in PREFERRED_MODELS_ORDER:
        if preferred in available:
            logger.info("Configured model '%s' unavailable; using verified Groq model '%s'.", candidate, preferred)
            return preferred

    return available[0]


def _extract_json(text: str) -> dict[str, Any]:
    """Parse JSON object from LLM output, handling markdown code fences if present."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise ExternalServiceError(
                "Groq AI returned an unexpected non-JSON response. Please try again."
            )
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ExternalServiceError(
                "Groq AI returned malformed JSON output. Please regenerate."
            ) from exc
    if not isinstance(parsed, dict):
        raise ExternalServiceError("Groq AI output must be a structured JSON object.")
    return parsed


def _translate_groq_error(exc: Exception) -> Exception:
    """Map Groq SDK exceptions to clean application errors without leaking secrets."""
    name = type(exc).__name__
    msg = str(exc)
    if "RateLimit" in name or "429" in msg:
        return RateLimitError(
            "Groq API rate limit reached. Please wait a moment and try again."
        )
    if "Authentication" in name or "401" in msg:
        return ConfigurationError(
            "Groq API authentication failed. Please verify GROQ_API_KEY in backend/.env."
        )
    if "Timeout" in name or "Connection" in name:
        return ExternalServiceError(
            "Unable to reach Groq Cloud within the timeout window. Check network connectivity and retry."
        )
    return ExternalServiceError(f"Groq AI request failed: {msg}")


def generate_structured_json(
    system_prompt: str,
    user_prompt: str,
    required_keys: list[str] | None = None,
    model: str | None = None,
    temperature: float = 0.4,
    max_tokens: int = 3200,
) -> tuple[dict[str, Any], str]:
    """Call Groq chat completions with JSON mode and validate required keys."""
    _enforce_demo_ai_quota()
    client = _get_groq_client()
    chosen_model = resolve_model(model)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        completion = client.chat.completions.create(
            model=chosen_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
    except Exception as exc:  # noqa: BLE001
        # Retry once without response_format if a specific model rejects json_object
        if "response_format" in str(exc).lower():
            try:
                completion = client.chat.completions.create(
                    model=chosen_model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
            except Exception as inner_exc:  # noqa: BLE001
                raise _translate_groq_error(inner_exc) from inner_exc
        else:
            raise _translate_groq_error(exc) from exc

    content = (completion.choices[0].message.content or "").strip()
    if not content:
        raise ExternalServiceError("Groq returned an empty response.")

    parsed = _extract_json(content)
    if required_keys:
        missing = [k for k in required_keys if k not in parsed]
        if missing:
            for k in missing:
                parsed[k] = ""
    return parsed, chosen_model


def generate_text(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    temperature: float = 0.3,
    max_tokens: int = 1600,
) -> tuple[str, str]:
    """Call Groq chat completions for grounded natural language responses."""
    _enforce_demo_ai_quota()
    client = _get_groq_client()
    chosen_model = resolve_model(model)
    try:
        completion = client.chat.completions.create(
            model=chosen_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
            max_tokens=max_tokens,
        )
    except Exception as exc:  # noqa: BLE001
        raise _translate_groq_error(exc) from exc

    content = (completion.choices[0].message.content or "").strip()
    if not content:
        raise ExternalServiceError("Groq returned an empty response.")
    return content, chosen_model
