/**
 * Kafe KDS REST API istemcisi.
 * Tüm 4xx/422 yanıtları backend'in birleşik hata zarfını ({detail: {code, message, items}}) kullanır;
 * bu zarf ApiError'a dönüştürülür.
 */

export const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

export type ApiErrorCode =
  | "NOT_FOUND"
  | "DUPLICATE_CODE"
  | "INSUFFICIENT_STOCK"
  | "INVALID_STATE"
  | "PRODUCT_HAS_NO_RECIPE"
  | "VALIDATION"
  | "FORBIDDEN"
  | "NETWORK"
  | "UNKNOWN";

export interface InsufficientItem {
  ingredient_code: string;
  ingredient_name: string;
  required: number;
  available: number;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: ApiErrorCode;
  readonly items: unknown[];

  constructor(status: number, code: ApiErrorCode, message: string, items: unknown[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.items = items;
  }
}

/** Backend'in döndürdüğü hata gövdesini ApiError'a çevirir. */
export function parseErrorBody(status: number, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (detail && typeof detail === "object" && !Array.isArray(detail)) {
    const d = detail as { code?: string; message?: string; items?: unknown[] };
    return new ApiError(
      status,
      (d.code as ApiErrorCode) ?? "UNKNOWN",
      d.message ?? `İstek başarısız oldu (HTTP ${status}).`,
      Array.isArray(d.items) ? d.items : [],
    );
  }
  if (Array.isArray(detail)) {
    // FastAPI'nin varsayılan doğrulama zarfı (yedek)
    return new ApiError(status, "VALIDATION", "Girilen değerler geçersiz.", detail);
  }
  if (typeof detail === "string") return new ApiError(status, "UNKNOWN", detail);
  return new ApiError(status, "UNKNOWN", `İstek başarısız oldu (HTTP ${status}).`);
}

type Query = Record<string, string | number | boolean | undefined | null>;

export function buildUrl(path: string, query?: Query): string {
  const url = new URL(path, API_URL.endsWith("/") ? API_URL : API_URL + "/");
  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
    }
  }
  return url.toString();
}

async function request<T>(method: string, path: string, opts: { query?: Query; body?: unknown; form?: FormData } = {}): Promise<T> {
  const init: RequestInit = { method, headers: {} };
  if (opts.form) {
    init.body = opts.form;
  } else if (opts.body !== undefined) {
    init.body = JSON.stringify(opts.body);
    (init.headers as Record<string, string>)["Content-Type"] = "application/json";
  }
  let res: Response;
  try {
    res = await fetch(buildUrl(path.replace(/^\//, ""), opts.query), init);
  } catch {
    throw new ApiError(0, "NETWORK", `API'ye ulaşılamadı (${API_URL}). Backend çalışıyor mu?`);
  }
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const data: unknown = text ? JSON.parse(text) : undefined;
  if (!res.ok) throw parseErrorBody(res.status, data);
  return data as T;
}

export const http = {
  get: <T>(path: string, query?: Query) => request<T>("GET", path, { query }),
  post: <T>(path: string, body?: unknown, query?: Query) => request<T>("POST", path, { body, query }),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, { body }),
  del: <T = void>(path: string) => request<T>("DELETE", path),
  upload: <T>(path: string, form: FormData) => request<T>("POST", path, { form }),
};
