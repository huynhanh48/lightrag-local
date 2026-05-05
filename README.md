# Internal AI API Gateway

FastAPI gateway over Ollama + LightRAG with isolated workspaces, OCR, and
admin/client API keys. See `AGENTS.MD` for the full architectural spec.

## Layout

```
app/                       FastAPI gateway (routers, schemas, security, utils)
RAGOrchestrator/           Patterns layer (Composite, Strategy, Factory,
                           Registry, Template Method, Adapter)
RAGOrchestrator/Adapters/  Wraps lightrag-hku, Ollama HTTP, PyMuPDF, PaddleOCR
storage/lightrag/<name>/   Per-workspace data (one folder per workspace)
```

## Requirements

- **Python 3.10+** (LightRAG and modern PEP-604 syntax used here).
- A running **Ollama** server with the LLM and embedding model pulled, e.g.:
  ```bash
  ollama pull qwen2.5:7b
  ollama pull bge-m3
  ```
- For Tesseract fallback: `brew install tesseract tesseract-lang`.

## Setup

The bundled `venv/` uses Python 3.8.20 which is too old. Create a fresh venv
on Python 3.11:

```bash
~/.pyenv/shims/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env to set ADMIN_API_KEYS / CLIENT_API_KEYS, etc.
```

## Run

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check: `GET /healthz`.

## Endpoints

| Method | Path                                                | Auth   | Notes |
| ------ | --------------------------------------------------- | ------ | ----- |
| GET    | `/v1/models`                                        | client | Lists Ollama models |
| POST   | `/v1/chat`                                          | client | General LLM chat (no RAG) |
| POST   | `/v1/embeddings`                                    | client | Ollama embeddings |
| POST   | `/v1/workspaces/{name}/search`                      | client | Text query against ONE workspace |
| POST   | `/v1/workspaces/{name}/search-file`                 | client | PDF/image query (multipart) |
| POST   | `/admin/workspaces`                                 | admin  | Create workspace |
| GET    | `/admin/workspaces`                                 | admin  | List workspaces |
| POST   | `/admin/workspaces/{name}/documents`                | admin  | Index PDF/image/text file |
| POST   | `/admin/workspaces/{name}/documents/text`           | admin  | Index raw text |

Auth is via the `x-api-key` header. Workspace names must match `^[a-z0-9_]{1,64}$`
(see `app/utils/path_guard.py`).

## Architecture notes

- **Workspace isolation**: each LightRAG instance has its own `storage/lightrag/<name>/`
  working dir. The factory (`RAGOrchestrator/LightRAGFactory`) refuses to share.
- **Adapter seam**: `lightrag-hku` is imported only from
  `RAGOrchestrator/Adapters/lightrag_adapter.py`. Same for Ollama, PyMuPDF, OCR.
- **OCR fallback chain**: PaddleOCR → Tesseract → EasyOCR. Engines are loaded
  lazily so missing libraries don't break boot.
- **Search ≠ Update**: search files are never auto-indexed (AGENTS.MD §5.1).
  Indexing requires admin auth.
# lightrag-local
