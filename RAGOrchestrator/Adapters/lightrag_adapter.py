"""LightRAGAdapter — wraps the official `lightrag-hku` library against any
ChatProvider (Ollama / OpenAI / Azure / Gemini / …).

The LLM and embedding callables LightRAG needs are built here from a pair
of `(ChatProvider, model_name)`. That keeps the whole rest of the codebase
provider-agnostic — the factory hands in two providers, the adapter wires
them into LightRAG's `llm_model_func` / `embedding_func` slots.

Storage profiles are unchanged:

* "file"     — JSON KV / NanoVectorDB / NetworkX (LightRAG defaults).
* "postgres" — PGKVStorage / PGVectorStorage / PGDocStatusStorage /
               PGGraphStorage. Each LightRAG workspace gets its own AGE
               graph (`<workspace>_<namespace>`).
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable, Literal

import numpy as np
from lightrag import LightRAG, QueryParam
from lightrag.kg.shared_storage import initialize_pipeline_status
from lightrag.utils import EmbeddingFunc

from RAGOrchestrator.Adapters.providers import ChatProvider

StorageBackend = Literal["file", "postgres"]


def _make_llm_func(
    provider: ChatProvider,
    model: str,
    *,
    num_predict: int,
) -> Callable[..., Awaitable[str]]:
    """Adapter that maps LightRAG's `llm_model_func` signature onto
    `ChatProvider.chat`. LightRAG calls this with positional/keyword
    arguments and expects a `str`."""

    async def _llm(
        prompt: str,
        system_prompt: str | None = None,
        history_messages: list[dict[str, Any]] | None = None,
        keyword_extraction: bool = False,
        **kwargs: Any,
    ) -> str:
        _ = keyword_extraction, kwargs  # LightRAG-side hints; provider ignores them
        messages: list[dict[str, Any]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        if history_messages:
            messages.extend(history_messages)
        messages.append({"role": "user", "content": prompt})
        result = await provider.chat(
            model=model,
            messages=messages,
            stream=False,
            options={"num_predict": num_predict},
        )
        return result.get("message", {}).get("content", "")

    return _llm


def _make_embedding_func(
    provider: ChatProvider,
    model: str,
    *,
    embedding_dim: int,
    max_token_size: int,
) -> EmbeddingFunc:
    # LightRAG's `EmbeddingFunc.__call__` reads `result.size` (numpy) to chunk
    # large batches, so the inner function must return a 2-D ndarray, not a
    # Python list. Wrap with `np.asarray` and pin float32 to match pgvector's
    # column type.
    async def _embed(texts: list[str]) -> np.ndarray:
        vectors = await provider.embeddings(model=model, prompt=texts)
        return np.asarray(vectors, dtype=np.float32)

    return EmbeddingFunc(
        embedding_dim=embedding_dim,
        max_token_size=max_token_size,
        func=_embed,
    )


class LightRAGAdapter:
    """Thin wrapper around `lightrag.LightRAG`, parameterised over providers."""

    def __init__(
        self,
        *,
        working_dir: str,
        llm_provider: ChatProvider,
        llm_model: str,
        embedding_provider: ChatProvider,
        embedding_model: str,
        embedding_dim: int,
        max_token_size: int = 4096,
        chunk_token_size: int = 800,
        entity_extract_max_gleaning: int = 1,
        language: str = "Vietnamese",
        llm_max_async: int = 1,
        llm_timeout_seconds: int = 600,
        llm_num_predict: int = 2048,
        storage_backend: StorageBackend = "file",
        workspace: str | None = None,
    ) -> None:
        self._working_dir = working_dir
        self._llm_provider = llm_provider
        self._llm_model = llm_model
        self._embedding_provider = embedding_provider
        self._embedding_model = embedding_model
        self._llm_num_predict = llm_num_predict
        self._storage_backend = storage_backend

        storage_kwargs = self._storage_kwargs(storage_backend, workspace)

        self._rag = LightRAG(
            working_dir=working_dir,
            llm_model_func=_make_llm_func(
                llm_provider, llm_model, num_predict=llm_num_predict
            ),
            llm_model_name=llm_model,
            llm_model_kwargs={},
            llm_model_max_async=llm_max_async,
            default_llm_timeout=llm_timeout_seconds,
            chunk_token_size=chunk_token_size,
            entity_extract_max_gleaning=entity_extract_max_gleaning,
            addon_params={"language": language},
            embedding_func=_make_embedding_func(
                embedding_provider,
                embedding_model,
                embedding_dim=embedding_dim,
                max_token_size=max_token_size,
            ),
            **storage_kwargs,
        )

    @staticmethod
    def _storage_kwargs(
        backend: StorageBackend, workspace: str | None
    ) -> dict[str, Any]:
        if backend == "file":
            return {}
        if backend == "postgres":
            kwargs: dict[str, Any] = {
                "kv_storage": "PGKVStorage",
                "vector_storage": "PGVectorStorage",
                "doc_status_storage": "PGDocStatusStorage",
                "graph_storage": "PGGraphStorage",
            }
            if workspace:
                kwargs["workspace"] = workspace
            return kwargs
        raise ValueError(f"unknown storage_backend: {backend!r}")

    async def initialize(self) -> None:
        await self._rag.initialize_storages()
        await initialize_pipeline_status()

    async def insert(self, content: str, *, file_path: str | None = None) -> Any:
        # Entity extraction always uses the workspace's bound LLM; LightRAG's
        # ainsert API does not expose a per-call model override. Callers that
        # want a different LLM at ingestion must create a new workspace bound
        # to that LLM.
        #
        # `file_path` is threaded through so LightRAG records the original
        # filename in `lightrag_doc_full.doc_name` instead of "unknown_source".
        return await self._rag.ainsert(content, file_paths=file_path)

    async def query(
        self,
        query_text: str,
        *,
        mode: str = "hybrid",
        llm_provider_override: ChatProvider | None = None,
        llm_model_override: str | None = None,
    ) -> Any:
        """Run aquery, optionally swapping the LLM (provider + model) per call.

        LightRAG's `QueryParam.model_func` is used in place of the bound LLM
        (see lightrag/operate.py:2935). Embedding is *not* overridable —
        embeddings are tied to the workspace's vector space and changing
        them would corrupt search.
        """
        param = QueryParam(mode=mode)
        if llm_model_override is not None and (
            llm_provider_override is not None or llm_model_override != self._llm_model
        ):
            provider = llm_provider_override or self._llm_provider
            param.model_func = _make_llm_func(
                provider, llm_model_override, num_predict=self._llm_num_predict
            )
        return await self._rag.aquery(query_text, param=param)

    @property
    def working_dir(self) -> str:
        return self._working_dir
