import type { ApiErrorResponse } from "@/types/api";

const DEFAULT_API_BASE_URL = "http://localhost:8000";

export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (raw === undefined) return DEFAULT_API_BASE_URL;
  if (raw === "" || raw === "/") return "";
  return raw.replace(/\/+$/, "");
}

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly errorCode: string;
  public readonly details?: unknown;

  constructor(
    message: string,
    status: number = 500,
    errorCode: string = "API_ERROR",
    details?: unknown
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  token?: string | null;
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestOptions = {}
): Promise<T> {
  const { body, headers, token, ...rest } = options;
  const normalizedPath = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  const url = `${getApiBaseUrl()}/api/v1${normalizedPath}`;

  const requestHeaders = new Headers(headers);
  if (body !== undefined && !(body instanceof FormData)) {
    requestHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    requestHeaders.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers: requestHeaders,
      credentials: "include",
      body:
        body === undefined
          ? undefined
          : body instanceof FormData
            ? body
            : JSON.stringify(body),
    });
  } catch (err) {
    throw new ApiClientError(
      err instanceof Error
        ? `Unable to reach backend service: ${err.message}`
        : "Unable to reach backend service.",
      0,
      "NETWORK_ERROR"
    );
  }

  if (!response.ok) {
    let parsed: Partial<ApiErrorResponse> | null = null;
    try {
      parsed = (await response.json()) as Partial<ApiErrorResponse>;
    } catch {
      parsed = null;
    }

    throw new ApiClientError(
      parsed?.message || `Request failed with status ${response.status}.`,
      response.status,
      parsed?.error_code || `HTTP_${response.status}`,
      parsed?.details
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
