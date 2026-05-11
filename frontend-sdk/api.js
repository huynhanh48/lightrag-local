/**
 * LightRAG Gateway — frontend SDK (vanilla JS, framework-agnostic).
 *
 * Usage:
 *   import { createClient } from './api.js';
 *   const api = createClient({ baseUrl: 'http://localhost:8000', apiKey: 'sk_...' });
 *   const { models } = await api.listModels();
 *
 * Auth: every call sends `Authorization: Bearer <apiKey>`.
 *   - For admin endpoints (workspaces, api-keys, providers/status) use the
 *     MASTER_API_KEY or an admin-role gateway key.
 *   - For /v1/* endpoints use any gateway key with the right permissions.
 */

const DEFAULT_TIMEOUT_MS = 120_000;

export function createClient({ baseUrl, apiKey, timeoutMs = DEFAULT_TIMEOUT_MS } = {}) {
  if (!baseUrl) throw new Error('createClient: baseUrl is required');
  if (!apiKey) throw new Error('createClient: apiKey is required');

  const root = baseUrl.replace(/\/+$/, '');

  async function request(path, { method = 'GET', body, isForm = false, signal } = {}) {
    const url = `${root}${path}`;
    const headers = { Authorization: `Bearer ${apiKey}` };
    let payload;
    if (body !== undefined) {
      if (isForm) {
        payload = body; // FormData — let the browser set Content-Type
      } else {
        headers['Content-Type'] = 'application/json';
        payload = JSON.stringify(body);
      }
    }
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    const linkedSignal = signal
      ? anySignal([signal, ctrl.signal])
      : ctrl.signal;

    let res;
    try {
      res = await fetch(url, { method, headers, body: payload, signal: linkedSignal });
    } finally {
      clearTimeout(timer);
    }

    const text = await res.text();
    const data = text ? safeJson(text) : null;
    if (!res.ok) {
      const message = (data && (data.message || data.detail)) || res.statusText;
      const err = new Error(`${res.status} ${message}`);
      err.status = res.status;
      err.body = data;
      throw err;
    }
    return data;
  }

  return {
    // ---------- LLM (/v1) ----------
    /** GET /v1/models — list models across configured backends. */
    listModels: () => request('/v1/models'),

    /**
     * POST /v1/chat — non-streaming chat completion.
     * @param {{messages: {role:'system'|'user'|'assistant', content:string}[], kind?:'azure'|'ollama', model?:string, options?:object}} body
     */
    chat: (body) => request('/v1/chat', { method: 'POST', body }),

    /**
     * POST /v1/embeddings — embed text(s).
     * @param {{input: string|string[], kind?:'azure'|'ollama', model?:string}} body
     */
    embeddings: (body) => request('/v1/embeddings', { method: 'POST', body }),

    // ---------- RAG search (/v1/workspaces/{workspace}) ----------
    /**
     * POST /v1/workspaces/{workspace}/search — text query against a workspace.
     * @param {string} workspace
     * @param {{text:string, mode?:'naive'|'local'|'global'|'hybrid', return_sources?:boolean}} body
     */
    searchText: (workspace, body) =>
      request(`/v1/workspaces/${encodeURIComponent(workspace)}/search`, {
        method: 'POST',
        body: { input_type: 'text', mode: 'hybrid', return_sources: true, ...body },
      }),

    /**
     * POST /v1/workspaces/{workspace}/search-file — search by uploading an image/PDF/docx.
     * @param {string} workspace
     * @param {File|Blob} file
     * @param {{mode?:string, return_sources?:boolean, query?:string}} opts
     */
    searchFile: (workspace, file, opts = {}) => {
      const fd = new FormData();
      fd.append('file', file);
      if (opts.query) fd.append('query', opts.query);
      if (opts.mode) fd.append('mode', opts.mode);
      if (opts.return_sources !== undefined)
        fd.append('return_sources', String(opts.return_sources));
      return request(
        `/v1/workspaces/${encodeURIComponent(workspace)}/search-file`,
        { method: 'POST', body: fd, isForm: true }
      );
    },

    // ---------- Admin: workspaces (/admin/workspaces) ----------
    /** POST /admin/workspaces — create a workspace. */
    createWorkspace: (body) =>
      request('/admin/workspaces', { method: 'POST', body }),

    /** GET /admin/workspaces — list workspaces. */
    listWorkspaces: () => request('/admin/workspaces'),

    /**
     * POST /admin/workspaces/{workspace}/documents — upload and index a file.
     * Accepts pdf, docx, image. OCR runs server-side.
     */
    indexDocument: (workspace, file) => {
      const fd = new FormData();
      fd.append('file', file);
      return request(
        `/admin/workspaces/${encodeURIComponent(workspace)}/documents`,
        { method: 'POST', body: fd, isForm: true }
      );
    },

    /**
     * POST /admin/workspaces/{workspace}/documents/text — index raw text.
     * @param {string} workspace
     * @param {{text:string, source?:string}} body
     */
    indexText: (workspace, body) =>
      request(
        `/admin/workspaces/${encodeURIComponent(workspace)}/documents/text`,
        { method: 'POST', body }
      ),

    /**
     * GET /admin/workspaces/{workspace}/documents — list uploaded files
     * with their indexing status (indexed | skipped_duplicate | failed).
     */
    listDocuments: (workspace) =>
      request(`/admin/workspaces/${encodeURIComponent(workspace)}/documents`),

    /**
     * DELETE /admin/workspaces/{workspace} — wipe workspace end-to-end:
     * drops the Postgres schema, deletes metadata rows, and removes the
     * storage folder. Returns 204.
     */
    deleteWorkspace: (workspace) =>
      request(`/admin/workspaces/${encodeURIComponent(workspace)}`, {
        method: 'DELETE',
      }),

    // ---------- Admin: API keys (/admin/api-keys) ----------
    /**
     * POST /admin/api-keys — create a gateway key.
     * `raw_key` is returned ONCE.
     */
    createApiKey: (body) => request('/admin/api-keys', { method: 'POST', body }),

    /** GET /admin/api-keys */
    listApiKeys: () => request('/admin/api-keys'),

    /** GET /admin/api-keys/{id} */
    getApiKey: (id) => request(`/admin/api-keys/${id}`),

    /** PATCH /admin/api-keys/{id} */
    updateApiKey: (id, body) =>
      request(`/admin/api-keys/${id}`, { method: 'PATCH', body }),

    /** DELETE /admin/api-keys/{id} — master key only. */
    revokeApiKey: (id) => request(`/admin/api-keys/${id}`, { method: 'DELETE' }),

    // ---------- Admin: provider status ----------
    /** GET /admin/providers/status — which backends are configured + reachable. */
    providersStatus: () => request('/admin/providers/status'),
  };
}

// ---------- helpers ----------
function safeJson(text) {
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function anySignal(signals) {
  const ctrl = new AbortController();
  for (const s of signals) {
    if (s.aborted) {
      ctrl.abort(s.reason);
      break;
    }
    s.addEventListener('abort', () => ctrl.abort(s.reason), { once: true });
  }
  return ctrl.signal;
}
