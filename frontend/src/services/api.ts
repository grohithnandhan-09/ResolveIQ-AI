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
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      // ignore non-json error bodies
    }
    throw new ApiError(detail, res.status);
  }

  if (res.status === 204) {
    return {} as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => apiRequest<T>(path, { method: 'GET' }),
  post: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: 'POST',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  patch: <T>(path: string, body?: unknown) =>
    apiRequest<T>(path, {
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
    }),
  delete: <T>(path: string) => apiRequest<T>(path, { method: 'DELETE' }),
};
