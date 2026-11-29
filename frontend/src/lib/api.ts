const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';
export const API_ROOT = API_BASE.replace(/\/api\/v1\/?$/, '');

function parseErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string') return detail;
  if (detail && typeof detail === 'object') {
    const obj = detail as Record<string, unknown>;
    const msg = typeof obj.error === 'string' ? obj.error : fallback;
    const rem = typeof obj.remediation === 'string' && obj.remediation ? ` — ${obj.remediation}` : '';
    return `${msg}${rem}`;
  }
  return fallback;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let errMsg = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      errMsg = parseErrorDetail(body.detail, errMsg);
    } catch {
      // ignore json parse failure
    }
    throw new Error(errMsg);
  }
  return res.json() as Promise<T>;
}
