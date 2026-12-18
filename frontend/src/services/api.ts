/* Minimal API client with JWT handling. */

const API_BASE = (import.meta as any).env?.VITE_API_URL || "/api";

type Tokens = { access: string; refresh: string };

let tokens: Tokens | null = null;

export function loadTokens() {
  try {
    const raw = localStorage.getItem("imit_tokens");
    tokens = raw ? JSON.parse(raw) : null;
  } catch {
    tokens = null;
  }
  return tokens;
}

export function setTokens(next: Tokens | null) {
  tokens = next;
  if (next) localStorage.setItem("imit_tokens", JSON.stringify(next));
  else localStorage.removeItem("imit_tokens");
}

export function getTokens() {
  return tokens ?? loadTokens();
}

export class ApiError extends Error {
  status: number;
  data: any;
  constructor(status: number, data: any) {
    const msg =
      (data && (data.detail || (typeof data === "string" ? data : JSON.stringify(data)))) ||
      `Request failed (${status})`;
    super(typeof msg === "string" ? msg : JSON.stringify(msg));
    this.status = status;
    this.data = data;
  }
}

async function refreshAccess(): Promise<string | null> {
  const t = getTokens();
  if (!t?.refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh: t.refresh }),
    });
    if (!res.ok) return null;
    const data = await res.json();
    setTokens({ access: data.access, refresh: data.refresh || t.refresh });
    return data.access;
  } catch {
    return null;
  }
}

export async function request<T = any>(method: string, path: string, body?: any, opts: { raw?: boolean; retry?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  const t = getTokens();
  if (t?.access) headers["Authorization"] = `Bearer ${t.access}`;
  let payload: any = undefined;
  if (body instanceof FormData) {
    payload = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { method, headers, body: payload });
  } catch {
    throw new ApiError(0, { detail: "Cannot reach the server. Is the backend running on port 8000?" });
  }
  if (res.status === 401 && opts.retry !== false) {
    const fresh = await refreshAccess();
    if (fresh) return request<T>(method, path, body, { ...opts, retry: false });
  }
  if (opts.raw) {
    if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => ({})));
    return res as any;
  }
  const text = await res.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) throw new ApiError(res.status, data);
  return data as T;
}

export const api = {
  get: <T = any>(path: string) => request<T>("GET", path),
  post: <T = any>(path: string, body?: any) => request<T>("POST", path, body ?? {}),
  patch: <T = any>(path: string, body?: any) => request<T>("PATCH", path, body ?? {}),
  del: <T = any>(path: string) => request<T>("DELETE", path),
  upload: <T = any>(path: string, form: FormData, method = "POST") => request<T>(method, path, form),
  rawGet: (path: string) => request<Response>("GET", path, undefined, { raw: true }),
};

export function results<T = any>(data: any): T[] {
  if (!data) return [];
  return Array.isArray(data) ? data : data.results ?? [];
}

/* Download a private media file through the authenticated API and save it as a blob. */
export async function downloadMedia(url: string, fallbackName = "download") {
  const parsed = new URL(url, window.location.origin);
  const marker = parsed.pathname.indexOf("/api/");
  const path = marker >= 0 ? parsed.pathname.slice(marker + 4) : parsed.pathname;
  const res = await request<Response>("GET", path + parsed.search, undefined, { raw: true });
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(disposition);
  let name = fallbackName;
  if (match && match[1]) {
    const raw = match[1].replace(/"/g, "").trim();
    try { name = decodeURIComponent(raw); } catch { name = raw; }
  }
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.download = name;
  a.click();
  URL.revokeObjectURL(blobUrl);
}

export function mediaUrl(url?: string | null) {
  if (!url) return "";
  if (url.startsWith("http")) return url;
  return url;
}

export function apiBase() {
  return API_BASE;
}
