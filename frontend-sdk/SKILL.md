---
name: lightrag-frontend-sdk
description: Frontend usage guide for the LightRAG gateway HTTP API. Use when a developer asks how to call the backend from a web/JS frontend — auth flow, endpoints, request/response shapes, and the ready-to-use `api.js` client wrapper.
---

# LightRAG Gateway — Frontend SDK guide

This folder ships two things:

- **`api.js`** — a tiny, framework-agnostic JS client. Drop into any React/Vue/Svelte/vanilla project.
- **This file (`SKILL.md`)** — the cookbook for calling each endpoint from the frontend.

The backend is the FastAPI app in `app/` of this repo. All endpoints live on a single host (default `http://localhost:8000`) and authenticate with one bearer token.

---

## 1. Auth model (read this first)

There are **two kinds of tokens**:

| Token | Where it comes from | What it can do |
|-------|---------------------|----------------|
| `MASTER_API_KEY` | `.env` on the server | Bootstrap. Create the first admin key. Revoke keys. Never ship to the frontend. |
| Gateway key (`raw_key`) | `POST /admin/api-keys` returns it ONCE on creation | Day-to-day calls: chat, embeddings, search, upload. Scoped by `role` (`admin`/`user`) and per-permission flags. |

Frontend always uses a **gateway key**, never the master key.

Header on every call:

```
Authorization: Bearer <raw_key>
```

---

## 2. Quick start

```js
import { createClient } from './api.js';

const api = createClient({
  baseUrl: 'http://localhost:8000',
  apiKey: import.meta.env.VITE_GATEWAY_KEY, // or process.env.NEXT_PUBLIC_...
});

// 1. List models
const { models } = await api.listModels();

// 2. Chat
const reply = await api.chat({
  messages: [{ role: 'user', content: 'Xin chào' }],
});
console.log(reply.message.content);

// 3. Embed
const { embeddings } = await api.embeddings({ input: 'Câu cần embed' });

// 4. RAG search
const result = await api.searchText('acme_main', { text: 'phí dịch vụ?' });
```

---

## 3. Endpoint reference

### LLM (`/v1`)

| Method | Path | SDK | Purpose |
|--------|------|-----|---------|
| GET | `/v1/models` | `api.listModels()` | List available models across `azure` + `ollama` |
| POST | `/v1/chat` | `api.chat(body)` | Non-streaming chat completion |
| POST | `/v1/embeddings` | `api.embeddings(body)` | Text embedding |

**`chat` request body**

```ts
{
  messages: [{ role: 'system'|'user'|'assistant', content: string }],
  kind?: 'azure' | 'ollama',   // omit → uses key default
  model?: string,              // omit → uses key default
  options?: object,            // backend-specific (temperature, max_tokens, …)
}
```

**`chat` response**

```ts
{ model: string, message: { role: 'assistant', content: string }, done: true }
```

**`embeddings` request**

```ts
{ input: string | string[], kind?: 'azure'|'ollama', model?: string }
```

**`embeddings` response**

```ts
{ model: string, embeddings: number[][] }
```

### RAG search (`/v1/workspaces/{workspace}`)

| Method | Path | SDK | Purpose |
|--------|------|-----|---------|
| POST | `…/search` | `api.searchText(ws, body)` | Plain-text query |
| POST | `…/search-file` | `api.searchFile(ws, file, opts)` | OCR-then-query an image / PDF / DOCX |

**`searchText` body**

```ts
{
  text: string,
  mode?: 'naive' | 'local' | 'global' | 'hybrid',  // default: 'hybrid'
  return_sources?: boolean,                         // default: true
}
```

**`searchFile`**

`File` from an `<input type="file">`. The SDK wraps it in `FormData`.

```js
await api.searchFile('acme_main', fileInput.files[0], {
  query: 'optional question to ask about the file',
  mode: 'hybrid',
});
```

### Admin — workspaces (`/admin/workspaces`)

Need an admin gateway key.

| Method | Path | SDK |
|--------|------|-----|
| POST | `/admin/workspaces` | `api.createWorkspace({ name, display_name?, … })` |
| GET | `/admin/workspaces` | `api.listWorkspaces()` |
| POST | `…/{ws}/documents` | `api.indexDocument(ws, file)` |
| POST | `…/{ws}/documents/text` | `api.indexText(ws, { text, source? })` |

`name` rules: lowercase a-z0-9_, max 64 chars.

### Admin — API keys (`/admin/api-keys`)

Need an admin gateway key (or master for create-admin / delete).

| Method | Path | SDK | Notes |
|--------|------|-----|-------|
| POST | `/admin/api-keys` | `api.createApiKey(body)` | `raw_key` returned **once** |
| GET | `/admin/api-keys` | `api.listApiKeys()` | |
| GET | `…/{id}` | `api.getApiKey(id)` | |
| PATCH | `…/{id}` | `api.updateApiKey(id, body)` | partial update |
| DELETE | `…/{id}` | `api.revokeApiKey(id)` | master only |

**Create body** (`ApiKeyCreate`):

```ts
{
  name: string,
  role?: 'admin' | 'user',                   // default 'user'
  can_query?: boolean,                        // default true
  can_upload?: boolean,
  can_index?: boolean,
  can_use_text?: boolean,
  can_use_pdf?: boolean,
  can_use_image?: boolean,
  can_use_docx?: boolean,
  can_use_ocr?: boolean,
  allowed_workspaces?: string[],              // ['*'] = all
  allowed_models?: string[],                  // ['*'] = all
  default_llm_kind?: 'azure' | 'ollama',
  default_llm_model?: string,
  default_embedding_kind?: 'azure' | 'ollama',
  default_embedding_model?: string,
  expires_at?: string,                        // ISO8601
}
```

### Admin — provider status

| Method | Path | SDK |
|--------|------|-----|
| GET | `/admin/providers/status` | `api.providersStatus()` |

Returns which backends (`azure`, `ollama`) are configured + reachable. Useful for a settings page.

---

## 4. Error handling

Every error response from the backend has the shape:

```json
{ "message": "Human-readable error" }
```

`api.js` throws `Error` whose `.status` is the HTTP code and `.body` is the parsed response:

```js
try {
  await api.chat({ messages: [] });
} catch (err) {
  if (err.status === 401) signOut();
  else if (err.status === 422) showValidationErrors(err.body);
  else toast.error(err.message);
}
```

Common codes:

| Code | Meaning |
|------|---------|
| 401 | Missing / invalid / revoked key |
| 403 | Key lacks the permission (e.g. `can_upload=false` on an upload) |
| 404 | Workspace / api-key / model not found |
| 422 | Validation error (Pydantic) — `err.body` has field details |
| 500 | Server error — already logged on the server |

---

## 5. CORS

If the frontend is on a different origin (`localhost:5173` → `localhost:8000`), enable CORS on the backend (`app/main.py`'s `CORSMiddleware`). The default config usually allows `*` in dev — check `Settings` for `cors_origins` if a request fails preflight.

---

## 6. Streaming?

The current `/v1/chat` endpoint is **non-streaming**. For typewriter UX, poll or render `message.content` as it arrives in one shot. Streaming would require a new `/v1/chat/stream` route (SSE / chunked) — not implemented yet.

---

## 7. File layout

```
frontend-sdk/
├── api.js       # the client — copy into the frontend project
└── SKILL.md     # this file
```

`api.js` has zero dependencies — `fetch` + `AbortController` only. Works in modern browsers and Node 18+.
