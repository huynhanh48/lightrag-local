"""ChatProvider Protocol — common interface for the two supported backends.

Two providers exist, both built from `Settings`:
* `azure_openai` — Azure OpenAI Service (api-key in env, deployment as model).
* `ollama`       — local Ollama daemon.

Adding a third backend means a new module + a new branch in `factory.py`.
We deliberately keep this surface tiny instead of exposing a registry —
the project only needs Azure + Ollama and explicit branching is easier to
read than a plugin layer.
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class ChatProvider(Protocol):
    """Common interface for any LLM/embedding backend."""

    name: str

    async def list_models(self) -> list[dict[str, Any]]: ...

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        stream: bool = False,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]: ...

    async def embeddings(
        self, model: str, prompt: str | list[str]
    ) -> list[list[float]]: ...

    async def health(self) -> None:
        """Raise if unreachable. Default: ping list_models()."""
        await self.list_models()
