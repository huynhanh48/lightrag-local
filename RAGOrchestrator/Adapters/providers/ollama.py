"""Ollama provider — wraps the local /api/* HTTP surface."""

from __future__ import annotations

from typing import Any

import httpx


class OllamaProvider:
    name = "ollama"

    def __init__(self, *, host: str, timeout: float) -> None:
        self._host = host.rstrip("/")
        self._timeout = timeout

    async def list_models(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.get(f"{self._host}/api/tags")
            r.raise_for_status()
            return r.json().get("models", [])

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        stream: bool = False,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "stream": stream,
        }
        if options:
            payload["options"] = options
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(f"{self._host}/api/chat", json=payload)
            r.raise_for_status()
            return r.json()

    async def embeddings(
        self, model: str, prompt: str | list[str]
    ) -> list[list[float]]:
        prompts = [prompt] if isinstance(prompt, str) else list(prompt)
        out: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for item in prompts:
                r = await client.post(
                    f"{self._host}/api/embeddings",
                    json={"model": model, "prompt": item},
                )
                r.raise_for_status()
                out.append(r.json()["embedding"])
        return out

    async def health(self) -> None:
        await self.list_models()
