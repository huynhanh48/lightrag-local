"""Provider plugin package — Azure OpenAI + Ollama only.

Exposes a tiny surface so callers don't reach into individual modules:
* `ChatProvider` (the Protocol)
* `build_provider(kind, settings)`
* `KNOWN_KINDS` (the literal kinds accepted by the factory)
"""

from __future__ import annotations

from RAGOrchestrator.Adapters.providers.base import ChatProvider
from RAGOrchestrator.Adapters.providers.factory import (
    KNOWN_KINDS,
    ProviderKind,
    build_provider,
)

__all__ = ["ChatProvider", "ProviderKind", "KNOWN_KINDS", "build_provider"]
