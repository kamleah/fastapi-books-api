/**
 * Login route:  POST /api/auth/login  { email, password }
 *
 *   1. Forward the credentials to FastAPI (FASTAPI_LOGIN_PATH, default /api/users/login)
 *   2. FastAPI returns a JWT  { access_token }
 *   3. Store it in an HTTP-only cookie and tell the browser only { authenticated: true }
 *
 * HTTP-only means JavaScript cannot read the cookie, which protects the token from XSS.
 */
import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

// Name of the cookie. The other routes in app/api read the same name.
const COOKIE_NAME = "books_mcp_access_token";
const LOGIN_PATH = process.env.FASTAPI_LOGIN_PATH || "/api/users/login";

// `secure` is only set for HTTPS, otherwise the cookie would not work on http://localhost.
function cookieOptions(maxAge, request) {
  // NODE_ENV is production inside the Docker image even for local HTTP.
  // Set Secure only when the incoming browser connection is HTTPS.
  const forwardedProto = request.headers.get("x-forwarded-proto");
  const isHttps = forwardedProto
    ? forwardedProto.split(",")[0].trim() === "https"
    : new URL(request.url).protocol === "https:";

  return {
    httpOnly: true,
    secure: isHttps,
    sameSite: "lax",
    path: "/",
    maxAge,
  };
}

// Match the cookie lifetime to the token's own expiry (`exp` claim) so they expire together.
function getTokenLifetime(token, expiresIn) {
  const suppliedLifetime = Number(expiresIn);
  let maxAge = Number.isFinite(suppliedLifetime) && suppliedLifetime > 0
    ? Math.floor(suppliedLifetime)
    : 1800;

  try {
    const encodedPayload = token.split(".")[1];
    const claims = JSON.parse(Buffer.from(encodedPayload, "base64url").toString("utf8"));
    if (Number.isFinite(claims.exp)) {
      maxAge = Math.max(1, Math.floor(claims.exp - Date.now() / 1000));
    }
  } catch {
    // Token signature and validity are verified by FastAPI on protected requests.
  }
  return maxAge;
}

export async function POST(request) {
  let payload;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ detail: "Request body must be valid JSON." }, { status: 400 });
  }

  const email = typeof payload?.email === "string"
    ? payload.email.trim()
    : typeof payload?.username === "string"
      ? payload.username.trim()
      : "";
  const password = typeof payload?.password === "string" ? payload.password : "";

  if (!email || !password) {
    return NextResponse.json(
      { detail: "Email/username and password are required." },
      { status: 400 },
    );
  }

  const baseUrl = process.env.FASTAPI_BASE_URL;
  if (!baseUrl) {
    return NextResponse.json({ detail: "FASTAPI_BASE_URL is not configured." }, { status: 500 });
  }

  try {
    // This matches the supplied FastAPI curl request: JSON { email, password }.
    const upstream = await fetch(
      `${baseUrl.replace(/\/+$/, "")}${LOGIN_PATH.startsWith("/") ? LOGIN_PATH : `/${LOGIN_PATH}`}`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({ email, password }),
        cache: "no-store",
      },
    );

    const data = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      const detail = typeof data.detail === "string"
        ? data.detail
        : Array.isArray(data.detail)
          ? data.detail.map((item) => item?.msg).filter(Boolean).join(", ")
          : "Login failed. Check your credentials.";
      return NextResponse.json(
        { detail: detail || `Login failed (${upstream.status}).` },
        { status: upstream.status },
      );
    }

    const token = data.access_token;
    if (typeof token !== "string" || !token) {
      return NextResponse.json(
        { detail: "Login API succeeded but did not return an access_token. Check the FastAPI login response." },
        { status: 502 },
      );
    }

    const response = NextResponse.json({
      authenticated: true,
      tokenType: data.token_type || "bearer",
    });
    // Set the cookie on the response. httpOnly + sameSite=lax are the important security flags.
    response.cookies.set(
      COOKIE_NAME,
      token,
      cookieOptions(getTokenLifetime(token, data.expires_in), request),
    );
    return response;
  } catch (error) {
    console.error("FastAPI login proxy failed:", error);
    return NextResponse.json(
      { detail: "Could not connect to the FastAPI login endpoint. Check FASTAPI_BASE_URL and Docker networking." },
      { status: 502 },
    );
  }
}
