import { API_URL } from "@/lib/config";

export type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

interface ApiFetchOptions extends RequestInit {
  params?: Record<string, string | number | boolean>;
}

class ApiError extends Error {
  status: number;
  code?: string;
  details?: unknown;

  constructor(
    message: string,
    status: number,
    { code, details }: { code?: string; details?: unknown } = {}
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function buildUrl(path: string, params?: Record<string, string | number | boolean>): string {
  const url = new URL(path.startsWith("http") ? path : `${API_URL}${path}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      url.searchParams.append(key, String(value));
    }
  }
  return url.toString();
}

async function parseJson<T>(response: Response): Promise<T | null> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/json")) {
    return null;
  }
  try {
    return (await response.json()) as T;
  } catch {
    return null;
  }
}

export async function apiFetch<T = unknown>(
  path: string,
  options: ApiFetchOptions = {}
): Promise<T> {
  const { params, ...rest } = options;
  const url = buildUrl(path, params);

  const isFormData = rest.body instanceof FormData;
  const headers: Record<string, string> = {};

  let existingHeaders: Record<string, string> = {};
  if (rest.headers) {
    if (Array.isArray(rest.headers)) {
      for (const [key, value] of rest.headers) {
        existingHeaders[key] = value;
      }
    } else {
      existingHeaders = rest.headers as Record<string, string>;
    }
  }

  if (!isFormData && !existingHeaders["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  for (const [key, value] of Object.entries(existingHeaders)) {
    headers[key] = value;
  }

  const response = await fetch(url, {
    ...rest,
    credentials: "include",
    headers,
  });

  const body = await parseJson<T>(response);

  if (!response.ok) {
    const errorBody = (body as { detail?: string; code?: string; message?: string } | null) ?? {};
    throw new ApiError(
      errorBody.detail ?? errorBody.message ?? `Request failed with status ${response.status}`,
      response.status,
      { code: errorBody.code, details: errorBody }
    );
  }

  return body as T;
}

export { ApiError };

export default apiFetch;
