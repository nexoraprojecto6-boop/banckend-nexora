/**
 * Cliente HTTP. O access token vive só em memória; o refresh token em sessionStorage (limpo ao fechar o separador).
 * Compromisso conhecido: sessionStorage é legível por XSS — mitigado por CSP estrita (nginx.conf) e ausência de HTML
 * dinâmico. Evolução recomendada: refresh token em cookie httpOnly emitido pelo backend.
 */
import type { TokenPair } from "./types";

const BASE: string = import.meta.env.VITE_API_BASE ?? "/api/v1";
const RT_KEY = "vertil.rt";

let accessToken: string | null = null;
let onSessionExpired: (() => void) | null = null;
let refreshing: Promise<boolean> | null = null;

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown,
              public requestId?: string) {
    super(message);
  }
}

export const tokens = {
  set(pair: TokenPair) {
    accessToken = pair.access_token;
    sessionStorage.setItem(RT_KEY, pair.refresh_token);
  },
  clear() {
    accessToken = null;
    sessionStorage.removeItem(RT_KEY);
  },
  hasRefresh: () => sessionStorage.getItem(RT_KEY) !== null,
};

export function setSessionExpiredHandler(fn: () => void) { onSessionExpired = fn; }

async function parse(res: Response): Promise<unknown> {
  const text = await res.text();
  if (!text) return null;
  try { return JSON.parse(text); } catch { return text; }
}

function toError(res: Response, body: unknown): ApiError {
  const e = (body as { error?: { code?: string; message?: string; details?: unknown; request_id?: string } } | null)?.error;
  return new ApiError(res.status, e?.code ?? "HTTP_ERROR", e?.message ?? `Erro ${res.status}`, e?.details, e?.request_id);
}

export async function refreshSession(): Promise<boolean> {
  const rt = sessionStorage.getItem(RT_KEY);
  if (!rt) return false;
  refreshing ??= (async () => {  // um único refresh em simultâneo (o token roda a cada uso)
    try {
      const res = await fetch(`${BASE}/auth/refresh`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh_token: rt }),
      });
      if (!res.ok) { tokens.clear(); return false; }
      tokens.set((await res.json()) as TokenPair);
      return true;
    } catch { return false; } finally { refreshing = null; }
  })();
  return refreshing;
}

interface Options {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  form?: FormData;
  query?: Record<string, string | number | undefined>;
  idempotencyKey?: string;
  auth?: boolean;  // por defeito true
}

export async function api<T>(path: string, opts: Options = {}, retried = false): Promise<T> {
  const { method = "GET", body, form, query, idempotencyKey, auth = true } = opts;
  const qs = query ? new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== "")
    .map(([k, v]) => [k, String(v)])).toString() : "";
  const headers: Record<string, string> = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}${qs ? `?${qs}` : ""}`, {
      method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Sem ligação ao servidor. Verifique a sua rede e tente novamente.");
  }
  if (res.status === 401 && auth && !retried && tokens.hasRefresh()) {
    if (await refreshSession()) return api<T>(path, opts, true);
    onSessionExpired?.();
  }
  const data = await parse(res);
  if (!res.ok) throw toError(res, data);
  return data as T;
}

/** Descarrega um ficheiro protegido (ex.: comprovativo) com o token de sessão. */
export async function apiBlob(path: string, retried = false): Promise<Blob> {
  const headers: Record<string, string> = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { headers });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Sem ligação ao servidor. Verifique a sua rede e tente novamente.");
  }
  if (res.status === 401 && !retried && tokens.hasRefresh()) {
    if (await refreshSession()) return apiBlob(path, true);
    onSessionExpired?.();
  }
  if (!res.ok) throw toError(res, await parse(res));
  return res.blob();
}

/** Texto amigável para mostrar ao utilizador (inclui o ID do pedido para o suporte). */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) {
    const detail = Array.isArray(e.details) && e.code === "WEAK_PASSWORD"
      ? ` Requisitos em falta: ${(e.details as string[]).join(", ")}.` : "";
    return `${e.message}${detail}${e.requestId ? ` (ref. ${e.requestId.slice(0, 8)})` : ""}`;
  }
  if (e instanceof Error && e.message) return e.message;
  return "Ocorreu um erro inesperado.";
}
