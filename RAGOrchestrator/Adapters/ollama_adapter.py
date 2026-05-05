"""OllamaAdapter — used by the General LLM API (AGENTS.MD §4.1).

Calls Ollama's HTTP API directly. We do NOT expose Ollama to the internet
(see §11.1) — this adapter must only be used server-side behind FastAPI.
"""
from __future__ import annotations

from typing import AsyncIterator

import httpx


class OllamaAdapter:
    def __init__(self, host: str = "http://localhost:11434", timeout: float = 300.0) -> None:
        self._host = host.rstrip("/")
        self._timeout = timeout

    async def list_models(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.get(f"{self._host}/api/tags")
            response.raise_for_status()
            return response.json().get("models", [])

    async def chat(
        self,
        model: str,
        messages: list[dict],
        *,
        stream: bool = False,
        options: dict | None = None,
    ) -> dict:
        payload: dict = {"model": model, "messages": messages, "stream": stream}
        if options:
            payload["options"] = options
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(f"{self._host}/api/chat", json=payload)
            response.raise_for_status()
            return response.json()

    async def chat_stream(
        self,
        model: str,
        messages: list[dict],
        *,
        options: dict | None = None,
    ) -> AsyncIterator[dict]:
        import json

        payload: dict = {"model": model, "messages": messages, "stream": True}
        if options:
            payload["options"] = options
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            async with client.stream("POST", f"{self._host}/api/chat", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    yield json.loads(line)

    async def embeddings(self, model: str, prompt: str | list[str]) -> list[list[float]]:
        prompts = [prompt] if isinstance(prompt, str) else list(prompt)
        embeddings: list[list[float]] = []
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for item in prompts:
                response = await client.post(
                    f"{self._host}/api/embeddings",
                    json={"model": model, "prompt": item},
                )
                response.raise_for_status()
                embeddings.append(response.json()["embedding"])
        return embeddings
