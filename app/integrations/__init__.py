"""Adapters around third-party engines (Ollama, LightRAG, OCR, PDF).

The concrete adapters live in `RAGOrchestrator/`. This package only exposes
FastAPI `Depends` factories that pull pre-built singletons out of the
composition root (`app.services.container`). Services consume those factories
so they never touch the global container directly.
"""
