"""Azure OpenAI provider.

Different from OpenAI direct in three ways:
* URL shape: `{endpoint}/openai/deployments/{deployment}/{op}?api-version=…`
* Auth header: `api-key: <key>` (not `Authorization: Bearer`).
* `model` here means the *deployment name*, not the OpenAI model id —
  multiple deployments can share the same underlying model with different
  quota/rate limits, so the caller must pass the deployment name.

`list_models` queries `/openai/models?api-version=…` (data-plane base
models) instead of `/openai/deployments`. The deployments endpoint is
unreliable across api-versions and is not exposed at all on resources
fronted by Azure APIM in many tenants — it returns 404 even for valid
keys. The base-models list is sufficient for a health probe; deployment
names are operator-supplied (workspace binding / api-key default).
"""

from __future__ import annotations

from typing import Any

import httpx


class AzureOpenAIProvider:
    name = "azure"

    def __init__(
        self,
        *,
        endpoint: str,
        api_version: str,
        api_key: str,
        timeout: float,
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._api_version = api_version
        self._api_key = api_key
        self._timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"api-key": self._api_key, "Content-Type": "application/json"}

    def _qs(self) -> dict[str, str]:
        return {"api-version": self._api_version}

    async def list_models(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.get(
                f"{self._endpoint}/openai/models",
                headers=self._headers(),
                params=self._qs(),
            )
            r.raise_for_status()
            data = r.json().get("data", [])
        return [
            {"name": item.get("id", ""), "size": None, "digest": item.get("id")}
            for item in data
        ]

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        stream: bool = False,
        options: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"messages": messages, "stream": stream}
        if options:
            if "temperature" in options:
                payload["temperature"] = options["temperature"]
            if "top_p" in options:
                payload["top_p"] = options["top_p"]
            if "num_predict" in options:
                payload["max_tokens"] = options["num_predict"]
        url = f"{self._endpoint}/openai/deployments/{model}/chat/completions"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(
                url, json=payload, headers=self._headers(), params=self._qs()
            )
            r.raise_for_status()
            data = r.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        return {
            "message": {
                "role": msg.get("role", "assistant"),
                "content": msg.get("content", ""),
            },
            "done": True,
            "raw": data,
        }

    async def embeddings(
        self, model: str, prompt: str | list[str]
    ) -> list[list[float]]:
        prompts = [prompt] if isinstance(prompt, str) else list(prompt)
        url = f"{self._endpoint}/openai/deployments/{model}/embeddings"
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            r = await client.post(
                url,
                json={"input": prompts},
                headers=self._headers(),
                params=self._qs(),
            )
            r.raise_for_status()
            data = r.json()
        return [item["embedding"] for item in data.get("data", [])]

    async def health(self) -> None:
        await self.list_models()
