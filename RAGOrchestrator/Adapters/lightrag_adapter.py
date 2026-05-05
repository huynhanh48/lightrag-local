"""LightRAGAdapter — uses the official `lightrag-hku` library against an
Ollama backend. Per the user's directive: do NOT roll our own RAG; delegate
to LightRAG. Per AGENTS.MD §3: each adapter binds to ONE working_dir and
must never query another workspace's storage.
"""
from __future__ import annotations

from typing import Any

from lightrag import LightRAG, QueryParam
from lightrag.kg.shared_storage import initialize_pipeline_status
from lightrag.llm.ollama import ollama_embed, ollama_model_complete
from lightrag.utils import EmbeddingFunc


class LightRAGAdapter:
    """Thin wrapper around `lightrag.LightRAG`.

    The adapter is the only place in the codebase that imports `lightrag`.
    All higher layers (workspace/pipeline/router) speak this interface.
    """

    def __init__(
        self,
        *,
        working_dir: str,
        llm_model: str,
        embedding_model: str,
        embedding_dim: int,
        ollama_host: str,
        max_token_size: int = 8192,
    ) -> None:
        self._working_dir = working_dir
        self._llm_model = llm_model
        self._embedding_model = embedding_model
        self._ollama_host = ollama_host

        self._rag = LightRAG(
            working_dir=working_dir,
            llm_model_func=ollama_model_complete,
            llm_model_name=llm_model,
            llm_model_kwargs={"host": ollama_host, "options": {"num_ctx": max_token_size}},
            embedding_func=EmbeddingFunc(
                embedding_dim=embedding_dim,
                max_token_size=max_token_size,
                # `.func` bypasses the lib's bge-m3-only @wrap_embedding_func_with_attrs(embedding_dim=1024)
                # so our configured embedding_dim is what actually validates.
                func=lambda texts: ollama_embed.func(
                    texts, embed_model=embedding_model, host=ollama_host
                ),
            ),
        )

    async def initialize(self) -> None:
        # LightRAG requires explicit storage init + pipeline status before use.
        await self._rag.initialize_storages()
        await initialize_pipeline_status()

    async def insert(self, content: str) -> Any:
        # `ainsert` (async) — never use sync `insert` from request handlers.
        return await self._rag.ainsert(content)

    async def query(self, query_text: str, *, mode: str = "hybrid") -> Any:
        return await self._rag.aquery(query_text, param=QueryParam(mode=mode))

    @property
    def working_dir(self) -> str:
        return self._working_dir
