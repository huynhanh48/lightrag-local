"""App configuration — loaded once at startup via pydantic-settings.

Settings are read from environment variables (and `.env` when present).
Field names map 1:1 to UPPER_SNAKE env vars; the few legacy env names that
don't match the field name are pinned via `validation_alias`.

Required secrets (e.g. `master_api_key`) declare no default — pydantic
raises `ValidationError` at construction time when they are missing, so the
app fails fast (AGENTS.MD §11).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

CorsOriginList = Annotated[list[str], NoDecode]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        frozen=True,
    )

    # Default provider for /v1/chat & /v1/embeddings when caller omits `kind`.
    # Must be one of: 'azure', 'ollama'.
    default_provider_kind: str = Field(
        default="ollama", validation_alias="DEFAULT_PROVIDER_KIND"
    )
    default_llm_model: str = "qwen2.5:7b"
    default_embedding_model: str = "bge-m3"
    embedding_dim: int = 1024

    # Ollama
    ollama_host: str = "http://localhost:11434"
    ollama_timeout_seconds: float = Field(
        default=300.0, validation_alias="OLLAMA_TIMEOUT_SECONDS"
    )

    # Azure OpenAI — endpoint, api version, key all from env. Optional at boot
    # so an Ollama-only deployment doesn't have to set them; the provider
    # factory raises a clear error if `kind='azure'` is selected without them.
    azure_openai_endpoint: str | None = Field(
        default=None, validation_alias="AZURE_OPENAI_ENDPOINT"
    )
    azure_openai_api_version: str = Field(
        default="2024-10-21", validation_alias="AZURE_OPENAI_API_VERSION"
    )
    azure_openai_api_key: str | None = Field(
        default=None, validation_alias="AZURE_OPENAI_API_KEY"
    )
    azure_openai_timeout_seconds: float = Field(
        default=120.0, validation_alias="AZURE_OPENAI_TIMEOUT_SECONDS"
    )

    # Concurrency / timeout for LightRAG's LLM workers. On a single-GPU host
    # (e.g. Apple M1) parallel calls against one Ollama backend just time-slice
    # the GPU and blow the per-call timeout, so default to 1 worker + 600s.
    llm_max_async: int = 1
    llm_timeout_seconds: int = Field(default=600, validation_alias="LLM_TIMEOUT")
    # Cap output tokens per Ollama call. Without this, Ollama uses
    # `num_predict=-2` ("fill context") and a model with weak stop-tokens can
    # ramble for thousands of tokens, blowing the worker timeout.
    llm_num_predict: int = Field(default=2048, validation_alias="LLM_NUM_PREDICT")

    # Storage
    storage_root: str = "storage"

    # LightRAG extraction tuning — workarounds for small-model entity extraction
    # warnings ("found N/4 fields"). Smaller chunks help; gleaning is expensive
    # (each pass = another full LLM call with the prior conversation appended).
    rag_chunk_token_size: int = 800
    rag_entity_gleaning: int = 1
    rag_language: str = "Vietnamese"
    # Ollama `num_ctx` for LightRAG calls. 4096 is plenty for 800-token chunks
    # plus the extraction prompt; larger ctx blows up KV cache and triggers
    # Metal swap on M1-class machines.
    rag_max_token_size: int = Field(default=4096, validation_alias="RAG_MAX_TOKEN_SIZE")

    # OCR
    ocr_primary_engine: str = Field(default="paddleocr", validation_alias="OCR_PRIMARY")
    ocr_paddle_lang: str = "vi"
    ocr_tesseract_lang: str = "vie+eng"
    # Paddle 3.x picks device from the installed paddle wheel; this flag is now
    # only consumed by EasyOCR.
    ocr_use_gpu: bool = False
    # Preload OCR models at boot so the first request doesn't pay the
    # model-download / model-load cost.
    ocr_preload: bool = True
    # Engines that produce a result shorter than this are treated as failed,
    # so the next engine in the chain is tried. Helps reject "1 char of noise".
    ocr_min_chars: int = 5

    # Master key — single env-based super-admin secret. Used to bootstrap the
    # API-key DB (e.g. an admin frontend creates the first DB-issued admin key
    # using this value). Required: app fails fast if missing.
    master_api_key: str

    # Postgres / pgvector — when `pg_enabled=True` the LightRAG factory routes
    # KV / Vector / DocStatus storage to Postgres and creates one schema per
    # workspace (`<pg_schema_prefix><workspace>`) so tenants are isolated at
    # the schema level. Graph storage stays on NetworkX because the
    # `pgvector/pgvector:pg15` image ships pgvector but not Apache AGE.
    pg_enabled: bool = True
    pg_host: str = Field(default="localhost", validation_alias="POSTGRES_HOST")
    pg_port: int = Field(default=5434, validation_alias="POSTGRES_PORT")
    pg_user: str = Field(default="postgres", validation_alias="POSTGRES_USER")
    pg_password: str = Field(default="postgres", validation_alias="POSTGRES_PASSWORD")
    pg_database: str = Field(default="rag_db", validation_alias="POSTGRES_DATABASE")
    pg_max_connections: int = Field(
        default=12, validation_alias="POSTGRES_MAX_CONNECTIONS"
    )
    pg_schema_prefix: str = "ws_"

    # MinIO — object storage for uploaded source documents. The backend streams
    # the upload payload into `minio_bucket` under a per-workspace prefix; the
    # DB `documents.object_key` holds the pointer. App fails fast in
    # MinIOAdapter init if the bucket is missing.
    minio_endpoint: str = Field(
        default="localhost:9000", validation_alias="MINIO_ENDPOINT"
    )
    minio_access_key: str = Field(
        default="minioadmin", validation_alias="MINIO_ROOT_USER"
    )
    minio_secret_key: str = Field(
        default="minioadmin", validation_alias="MINIO_ROOT_PASSWORD"
    )
    minio_bucket: str = Field(
        default="lightrag-documents", validation_alias="MINIO_BUCKET"
    )
    minio_secure: bool = Field(default=False, validation_alias="MINIO_SECURE")
    minio_region: str | None = Field(default=None, validation_alias="MINIO_REGION")

    # Limits — global ceiling for any upload, plus per-type fine-grained caps.
    max_upload_mb: int = 50
    max_pdf_mb: int = 50
    max_image_mb: int = 10
    max_docx_mb: int = 20
    max_text_mb: int = 5
    # Page cap protects OCR / extraction from a single huge PDF.
    max_pdf_pages: int = 200

    # CORS — comma-separated list of allowed origins. `*` allows any origin
    # but disables credentialed requests; in production set explicit origins.
    cors_origins: CorsOriginList = Field(
        default_factory=lambda: ["*"], validation_alias="CORS_ORIGINS"
    )
    cors_allow_credentials: bool = Field(
        default=False, validation_alias="CORS_ALLOW_CREDENTIALS"
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    # `master_api_key` has no default — pydantic-settings populates it from
    # the env at construction time. Pyright can't see that, hence the ignore.
    return Settings()  # type: ignore[call-arg]
