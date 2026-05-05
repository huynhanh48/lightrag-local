"""App configuration — loaded once at startup. AGENTS.MD §11: never expose
secrets via logs/responses; everything sensitive comes from env vars.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache


def _split_csv(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(part.strip() for part in value.split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    # Ollama
    ollama_host: str = field(default_factory=lambda: os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    default_llm_model: str = field(default_factory=lambda: os.getenv("DEFAULT_LLM_MODEL", "qwen2.5:7b"))
    default_embedding_model: str = field(default_factory=lambda: os.getenv("DEFAULT_EMBEDDING_MODEL", "bge-m3"))
    embedding_dim: int = field(default_factory=lambda: int(os.getenv("EMBEDDING_DIM", "1024")))

    # Storage
    storage_root: str = field(default_factory=lambda: os.getenv("STORAGE_ROOT", "storage"))

    # OCR
    ocr_primary_engine: str = field(default_factory=lambda: os.getenv("OCR_PRIMARY", "paddleocr"))
    ocr_paddle_lang: str = field(default_factory=lambda: os.getenv("OCR_PADDLE_LANG", "vi"))
    ocr_tesseract_lang: str = field(default_factory=lambda: os.getenv("OCR_TESSERACT_LANG", "vie+eng"))
    ocr_use_gpu: bool = field(default_factory=lambda: os.getenv("OCR_USE_GPU", "false").lower() == "true")

    # API key auth — comma-separated list. For real prod, use a DB.
    admin_api_keys: tuple[str, ...] = field(default_factory=lambda: _split_csv(os.getenv("ADMIN_API_KEYS")))
    client_api_keys: tuple[str, ...] = field(default_factory=lambda: _split_csv(os.getenv("CLIENT_API_KEYS")))

    # Limits
    max_upload_mb: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_MB", "25")))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
