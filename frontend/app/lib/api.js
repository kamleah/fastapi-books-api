/**
 * Browser-side API client.
 *
 * Browser -> same-origin Next.js routes:
 *   /api/backend/*  -> FastAPI REST API
 *   /api/auth/*     -> login/session/logout
 *
 * FASTAPI_BASE_URL is only read by Next.js route handlers, never exposed
 * to browser JavaScript. This avoids browser CORS for proxied API calls.
 */

// A custom error that also carries the HTTP status, so the UI can react to 401/404/409 etc.
export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// FastAPI reports errors as {"detail": ...} (a string, or a list for validation
// errors). This turns any of those shapes into one readable message.
function extractMessage(data, status) {
  if (data && typeof data === "object") {
    const detail = data.detail;
    if (Array.isArray(detail)) {
      const joined = detail.map((item) => item?.msg).filter(Boolean).join(", ");
      if (joined) return joined;
    }
    if (typeof detail === "string" && detail) return detail;
    if (typeof data.error === "string" && data.error) return data.error;
  }
  return `Request failed (${status}).`;
}

async function readResponse(response) {
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return response.json().catch(() => null);
  }
  const text = await response.text().catch(() => "");
  return text ? { detail: text } : null;
}

/** Call a FastAPI REST endpoint through the same-origin Next.js proxy. */
// The one function every page uses to call the backend. It prefixes /api/backend,
// sends/receives JSON and throws ApiError on failure.
export async function request(path, { method = "GET", body, signal, headers = {} } = {}) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = normalizedPath.startsWith("/api/backend/")
    ? normalizedPath
    : `/api/backend${normalizedPath}`;

  let response;
  try {
    response = await fetch(url, {
      method,
      headers: {
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      cache: "no-store",
      credentials: "same-origin",
      signal,
    });
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the application server. Check your connection and try again.");
  }

  const data = await readResponse(response);
  if (!response.ok) throw new ApiError(extractMessage(data, response.status), response.status);
  return data;
}

/** Authenticate through Next.js; the JWT is stored in an HTTP-only cookie. */
// Logs in through the Next.js route /api/auth/login, which stores the JWT in an
// HTTP-only cookie (JavaScript can never read it).
export async function login({ email, password }) {
  let response;
  try {
    response = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      credentials: "same-origin",
      cache: "no-store",
      body: JSON.stringify({ email, password }),
    });
  } catch {
    throw new ApiError("Cannot reach the login service. Check that the frontend is running.");
  }

  const data = await readResponse(response);
  if (!response.ok) throw new ApiError(extractMessage(data, response.status), response.status);
  if (!data?.authenticated) throw new ApiError("Login did not establish an authenticated session.");
  return data;
}

// Asks the server 'am I logged in?'. Used once on page load by AuthProvider.
export async function getSession() {
  const response = await fetch("/api/auth/session", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store",
  });
  const data = await readResponse(response);
  if (!response.ok) throw new ApiError(extractMessage(data, response.status), response.status);
  return data || { authenticated: false };
}

export async function logout() {
  const response = await fetch("/api/auth/logout", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
  });
  const data = await readResponse(response);
  if (!response.ok) throw new ApiError(extractMessage(data, response.status), response.status);
  return data;
}
