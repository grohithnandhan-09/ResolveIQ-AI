const rawApiUrl = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');
const normalizedApiUrl =
  rawApiUrl &&
  !rawApiUrl.includes('.') &&
  !rawApiUrl.startsWith('http://') &&
  !rawApiUrl.startsWith('https://') &&
  !rawApiUrl.startsWith('localhost')
    ? `https://${rawApiUrl}.onrender.com`
    : rawApiUrl;
const API_BASE = normalizedApiUrl
  ? normalizedApiUrl.startsWith('http://') || normalizedApiUrl.startsWith('https://')
    ? normalizedApiUrl
    : `https://${normalizedApiUrl}`
  : '';

const envTimeout = Number(import.meta.env.VITE_API_TIMEOUT_MS);
export const DEFAULT_TIMEOUT_MS = Number.isFinite(envTimeout) && envTimeout > 0 ? envTimeout : 35000;
export const AI_TIMEOUT_MS = Math.max(DEFAULT_TIMEOUT_MS, 75000);

export interface ApiRequestOptions extends RequestInit {
  timeoutMs?: number;
}

export function getToken(): string | null {
  return localStorage.getItem('resolveiq_token');
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem('resolveiq_token', token);
  } else {
    localStorage.removeItem('resolveiq_token');
  }
}

export class ApiError extends Error {
  status: number;
  isTimeout: boolean;
  isNetworkError: boolean;
  constructor(
    message: string,
    status: number,
    options?: { isTimeout?: boolean; isNetworkError?: boolean }
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.isTimeout = Boolean(options?.isTimeout);
    this.isNetworkError = Boolean(options?.isNetworkError);
  }
}

let unauthorizedHandler: (() => void) | null = null;
export function onUnauthorized(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {}
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, ...fetchOptions } = options;
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(fetchOptions.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...fetchOptions,
      headers,
      signal: fetchOptions.signal || controller.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ApiError(
        'The server is taking longer than expected to respond (it may be waking up from inactivity). Please try again.',
        408,
        { isTimeout: true }
      );
    }
    throw new ApiError(
      'Unable to reach the server. Please check your connection and try again.',
      0,
      { isNetworkError: true }
    );
  } finally {
    clearTimeout(timeoutId);
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === 'string') {
        detail = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        detail = data.detail.map((e: { msg?: string }) => e.msg || 'Validation error').join('; ');
      }
    } catch {
      // ignore non-json error bodies
    }
    if (res.status === 429) {
      detail = 'Too many requests. Please wait a few seconds and try again.';
    }
    if (
      res.status === 401 &&
      token &&
      !path.startsWith('/api/auth/login') &&
      !path.startsWith('/api/auth/register')
    ) {
      setToken(null);
      unauthorizedHandler?.();
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) {
    return {} as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string, opts?: ApiRequestOptions) =>
    apiRequest<T>(path, { ...opts, method: 'GET' }),
  post: <T>(path: string, body?: unknown, opts?: ApiRequestOptions) =>
    apiRequest<T>(path, {
      ...opts,
      method: 'POST',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(path: string, body?: unknown, opts?: ApiRequestOptions) =>
    apiRequest<T>(path, {
      ...opts,
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string, opts?: ApiRequestOptions) =>
    apiRequest<T>(path, { ...opts, method: 'DELETE' }),
};
