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

### Infrastructure (Postgres + MinIO)

`docker compose up -d` brings up:

| Service       | Port           | Purpose                                  |
| ------------- | -------------- | ---------------------------------------- |
| `postgres`    | `5434`         | PG16 + pgvector + Apache AGE (graph)     |
| `minio`       | `9000`         | S3-compatible object storage (API)       |
| `minio`       | `9001`         | MinIO web console                        |
| `minio-init`  | one-shot       | Creates the bucket on first start        |

Uploaded source files (PDF / image / DOCX / text) are streamed into the
MinIO bucket configured by `MINIO_BUCKET` (default `lightrag-documents`).
The `documents` table stores `filename` (original name) and `object_key`
(pointer into the bucket) — the file itself never lives in the repo.

After bringing the stack up:

```bash
docker compose up -d
alembic upgrade head   # creates the documents.object_key column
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
| POST   | `/v1/workspaces/{name}/search-file`                 | client | PDF/image/DOCX query (multipart) |
| POST   | `/admin/workspaces`                                 | admin  | Create workspace |
| GET    | `/admin/workspaces`                                 | admin  | List workspaces |
| POST   | `/admin/workspaces/{name}/documents`                | admin  | Index PDF/image/DOCX/text file |
| POST   | `/admin/workspaces/{name}/documents/text`           | admin  | Index raw text |

Supported input types per file: `text` (`.txt`/`.md`), `pdf`, `image`
(`.png`/`.jpg`/`.jpeg`/`.webp`/`.bmp`/`.tiff`), `docx`. Files are validated by
magic bytes (not just extension), capped per type via `MAX_*_MB`, and PDFs are
capped at `MAX_PDF_PAGES` pages.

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
- **Hybrid PDF extraction**: per page we combine PyMuPDF native text with
  PaddleOCR over each *embedded* image. Whole-page render fallback only fires
  when a page has neither. See `RAGOrchestrator/InputProcessor/PDFStrategy.py`.
- **Vietnamese normalizer**: NFC + dehyphenation + repeated-header/footer
  dedup runs after every Strategy and before LightRAG sees the text. See
  `app/utils/text_cleaner.py`.
- **DOCX**: paragraphs + tables in document order; embedded images OCR'd via
  the shared `OCRAdapter`. See `RAGOrchestrator/InputProcessor/DocxStrategy.py`.
- **Image preprocessing** (Pillow only): EXIF orientation fix, grayscale,
  autocontrast — runs before OCR. See `app/utils/image_preprocess.py`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

## Tuning notes

- **OCR first request is slow** (1–2 minutes) because EasyOCR downloads
  ~150 MB of detection + recognition models on first use. Set
  `OCR_PRELOAD=true` (default) to do this at boot instead. Models cache
  under `~/.EasyOCR/`.
- **PaddleOCR 3.x** changed its API (`use_gpu` removed, `.ocr()` →
  `.predict()`). The adapter targets 3.x; downgrading to 2.x will need a
  small revert in `RAGOrchestrator/Adapters/ocr_adapter.py`.
- **Tesseract** needs the system binary (`brew install tesseract
  tesseract-lang` on macOS). Without it, the chain falls through to
  EasyOCR, which still works but is slower.
- **`LLM output format error; found N/4 fields`** warnings come from
  LightRAG's entity extractor when a small LLM (≤7B) returns malformed
  rows. Mitigations already wired in: `RAG_CHUNK_TOKEN_SIZE=800` (smaller
  chunks), `RAG_ENTITY_GLEANING=2` (one extra pass), `RAG_LANGUAGE=Vietnamese`.
  If they persist, switch `DEFAULT_LLM_MODEL` to `qwen2.5:14b` or
  `gemma2:9b` for noticeably better instruction following.
# lightrag-local
