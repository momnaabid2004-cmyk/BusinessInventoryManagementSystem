/** Fetch wrapper: access token in memory, refresh token in an httpOnly cookie. */
const BASE = `${import.meta.env.VITE_API_URL ?? ""}/api/v1`;

export class ApiError extends Error {
  constructor(message: string, public status: number, public code: string) {
    super(message);
  }
}

export interface Session {
  access_token: string;
  user: { id: number; username: string; role: "admin" | "manager" | "staff"; full_name: string };
  permissions: string[];
}

let accessToken = "";
let refreshing: Promise<Session | null> | null = null;
let onSignedOut: () => void = () => {};

export const setSession = (session: Session | null) => { accessToken = session?.access_token ?? ""; };
export const setSignedOutHandler = (handler: () => void) => { onSignedOut = handler; };

export function refreshSession(): Promise<Session | null> {
  refreshing ??= fetch(`${BASE}/auth/refresh`, {
    method: "POST", credentials: "include", headers: { "X-Requested-With": "fetch" },
  })
    .then(async (r) => (r.ok ? ((await r.json()) as Session) : null))
    .catch(() => null)
    .then((session) => { setSession(session); refreshing = null; return session; });
  return refreshing;
}

interface Options { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal }

export async function send(path: string, options: Options = {}, retried = false): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method: options.method ?? "GET",
      credentials: "include",
      signal: options.signal,
      headers: {
        ...(options.body !== undefined && { "Content-Type": "application/json" }),
        ...(accessToken && { Authorization: `Bearer ${accessToken}` }),
        ...options.headers,
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError("Cannot reach the server. Check your connection and try again.", 0, "network");
  }
  if (response.status === 401 && !path.startsWith("/auth/login") && !retried) {
    if (await refreshSession()) return send(path, options, true);
    onSignedOut();
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(data?.error?.message ?? "Request failed", response.status, data?.error?.code ?? "error");
  }
  return response;
}

export async function request<T>(path: string, options?: Options): Promise<T> {
  const response = await send(path, options);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function query(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params))
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  const text = search.toString();
  return text ? `?${text}` : "";
}
