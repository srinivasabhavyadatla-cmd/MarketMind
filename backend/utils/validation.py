"""Input validation and sanitization utilities."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from utils.errors import ValidationError

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def require_non_empty_str(
    data: dict[str, Any], field: str, label: str | None = None, max_len: int = 5000
) -> str:
    """Validate that a required string field is present and non-empty."""
    name = label or field.replace("_", " ").capitalize()
    raw = data.get(field)
    if raw is None or not str(raw).strip():
        raise ValidationError(f"{name} is required.")
    cleaned = str(raw).strip()
    if len(cleaned) > max_len:
        raise ValidationError(f"{name} exceeds maximum length of {max_len} characters.")
    return cleaned


def optional_str(data: dict[str, Any], field: str, default: str = "", max_len: int = 10000) -> str:
    """Safely extract and trim an optional string field."""
    raw = data.get(field)
    if raw is None:
        return default
    cleaned = str(raw).strip()
    if len(cleaned) > max_len:
        raise ValidationError(
            f"{field.replace('_', ' ').capitalize()} exceeds maximum length of {max_len} characters."
        )
    return cleaned


def optional_int(
    data: dict[str, Any], field: str, default: int = 0, min_val: int | None = 0
) -> int:
    """Parse an integer field with optional lower bound."""
    raw = data.get(field)
    if raw is None or raw == "":
        return default
    try:
        val = int(float(raw))
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"{field.replace('_', ' ').capitalize()} must be a valid integer.") from exc
    if min_val is not None and val < min_val:
        raise ValidationError(f"{field.replace('_', ' ').capitalize()} must be >= {min_val}.")
    return val


def optional_float(
    data: dict[str, Any], field: str, default: float = 0.0, min_val: float | None = 0.0
) -> float:
    """Parse a float field with optional lower bound."""
    raw = data.get(field)
    if raw is None or raw == "":
        return default
    try:
        val = float(raw)
    except (ValueError, TypeError) as exc:
        raise ValidationError(f"{field.replace('_', ' ').capitalize()} must be a valid number.") from exc
    if min_val is not None and val < min_val:
        raise ValidationError(f"{field.replace('_', ' ').capitalize()} must be >= {min_val}.")
    return val


def validate_email(email: str) -> str:
    """Validate optional email format if provided."""
    cleaned = email.strip()
    if cleaned and not EMAIL_RE.match(cleaned):
        raise ValidationError("Invalid email address format.")
    return cleaned


def validate_date_iso(value: str, field_name: str = "Date") -> str:
    """Validate YYYY-MM-DD date string (or parse common formats into YYYY-MM-DD)."""
    raw = (value or "").strip()
    if not raw:
        raise ValidationError(f"{field_name} is required.")
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(raw, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValidationError(f"{field_name} must be in YYYY-MM-DD format (got '{raw}').")


def parse_positive_int(raw: str | None, name: str = "ID") -> int:
    """Parse a positive integer path or query parameter."""
    if raw is None or not str(raw).strip():
        raise ValidationError(f"{name} is required.")
    try:
        val = int(str(raw).strip())
    except ValueError as exc:
        raise ValidationError(f"{name} must be an integer.") from exc
    if val <= 0:
        raise ValidationError(f"{name} must be a positive integer.")
    return val


def ensure_safe_preference_key(key: str) -> str:
    """Prevent sensitive credentials/API keys from ever being persisted in SQLite."""
    normalized = key.strip().lower()
    forbidden_tokens = ("api_key", "secret", "token", "password", "credential")
    if any(tok in normalized for tok in forbidden_tokens):
        raise ValidationError(
            "Sensitive credentials and API keys cannot be stored in the database. Use backend environment variables."
        )
    allowed_keys = {
        "active_business_id",
        "preferred_tone",
        "currency",
        "groq_model",
        "hf_embedding_model",
        "date_format",
        "theme_preferences",
    }
    if normalized not in allowed_keys:
        raise ValidationError(f"Unsupported preference key: '{key}'.")
    return normalized
