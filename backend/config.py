"""Centralized configuration for the MarketMind backend."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(dotenv_path: Path | str | None = None, override: bool = False) -> bool:
        """Minimal stdlib .env fallback when python-dotenv is unavailable."""
        if not dotenv_path:
            return False
        path = Path(dotenv_path)
        if not path.is_file():
            return False
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if override or key not in os.environ:
                os.environ[key] = val
        return True

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _resolve_path(raw_path: str, default_rel: str) -> Path:
    value = (raw_path or default_rel).strip()
    candidate = Path(value)
    if candidate.is_absolute():
        return candidate
    return (BASE_DIR / candidate).resolve()


class Settings:
    """Application settings loaded from environment variables."""

    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"

    ALLOWED_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if origin.strip()
    ]

    DATABASE_PATH: Path = _resolve_path(
        os.getenv("DATABASE_PATH", ""), "data/marketmind.db"
    )
    CHROMA_PERSIST_DIR: Path = _resolve_path(
        os.getenv("CHROMA_PERSIST_DIR", ""), "data/chroma_db"
    )

    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    GROQ_FAST_MODEL: str = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant").strip()
    GROQ_TIMEOUT_SECONDS: int = int(os.getenv("GROQ_TIMEOUT_SECONDS", "45"))

    HF_EMBEDDING_MODEL: str = os.getenv(
        "HF_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    ).strip()
    HF_TOKEN: str = os.getenv("HF_TOKEN", "").strip()
    EMBEDDING_PROVIDER: str = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower() or "local"
    AUTO_SEED_DEMO_IF_EMPTY: bool = (
        os.getenv("AUTO_SEED_DEMO_IF_EMPTY", "false").lower() == "true"
    )

    MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
    MAX_UPLOAD_SIZE_BYTES: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    DEMO_ACCESS_PASSWORD: str = os.getenv("DEMO_ACCESS_PASSWORD", "").strip()
    DEMO_BLOCK_DESTRUCTIVE: bool = os.getenv("DEMO_BLOCK_DESTRUCTIVE", "false").lower() == "true"
    DEMO_AI_RATE_LIMIT_PER_MIN: int = int(os.getenv("DEMO_AI_RATE_LIMIT_PER_MIN", "0"))
    DEMO_AI_TOTAL_CAP: int = int(os.getenv("DEMO_AI_TOTAL_CAP", "0"))

    @classmethod
    def reload(cls) -> None:
        """Reload environment variables (useful in tests)."""
        load_dotenv(BASE_DIR / ".env", override=True)
        cls.HOST = os.getenv("HOST", "127.0.0.1")
        cls.PORT = int(os.getenv("PORT", "8000"))
        cls.DEBUG = os.getenv("DEBUG", "false").lower() == "true"
        cls.ALLOWED_ORIGINS = [
            origin.strip()
            for origin in os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            ).split(",")
            if origin.strip()
        ]
        cls.DATABASE_PATH = _resolve_path(
            os.getenv("DATABASE_PATH", ""), "data/marketmind.db"
        )
        cls.CHROMA_PERSIST_DIR = _resolve_path(
            os.getenv("CHROMA_PERSIST_DIR", ""), "data/chroma_db"
        )
        cls.GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
        cls.GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        cls.GROQ_FAST_MODEL = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant").strip()
        cls.GROQ_TIMEOUT_SECONDS = int(os.getenv("GROQ_TIMEOUT_SECONDS", "45"))
        cls.HF_EMBEDDING_MODEL = os.getenv(
            "HF_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ).strip()
        cls.HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
        cls.EMBEDDING_PROVIDER = (
            os.getenv("EMBEDDING_PROVIDER", "local").strip().lower() or "local"
        )
        cls.AUTO_SEED_DEMO_IF_EMPTY = (
            os.getenv("AUTO_SEED_DEMO_IF_EMPTY", "false").lower() == "true"
        )
        cls.MAX_UPLOAD_SIZE_MB = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
        cls.MAX_UPLOAD_SIZE_BYTES = cls.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        cls.DEMO_ACCESS_PASSWORD = os.getenv("DEMO_ACCESS_PASSWORD", "").strip()
        cls.DEMO_BLOCK_DESTRUCTIVE = os.getenv("DEMO_BLOCK_DESTRUCTIVE", "false").lower() == "true"
        cls.DEMO_AI_RATE_LIMIT_PER_MIN = int(os.getenv("DEMO_AI_RATE_LIMIT_PER_MIN", "0"))
        cls.DEMO_AI_TOTAL_CAP = int(os.getenv("DEMO_AI_TOTAL_CAP", "0"))

    @classmethod
    def is_groq_configured(cls) -> bool:
        key = cls.GROQ_API_KEY
        return bool(key and key != "your_groq_api_key_here")
