/**
 * Backend-for-frontend proxy:  /api/backend/<anything>  ->  FASTAPI_BASE_URL/<anything>
 *
 * Why proxy?
 *   1. The browser only talks to its own origin, so there are no CORS problems.
 *   2. FASTAPI_BASE_URL (and the JWT cookie) stay on the server.
 *   3. The route adds `Authorization: Bearer <token>` from the HTTP-only cookie.
 *
 * Example: GET /api/backend/api/v1/books?page=2  ->  GET http://api:8000/api/v1/books?page=2
 */
import { cookies } from "next/headers";
import { NextResponse } from "next/server";

// Never cache: always forward the request to FastAPI.
export const dynamic = "force-dynamic";

async function proxy(request, context) {
  const { path = [] } = await context.params;
  // Read at RUNTIME from the container's environment. Inside Docker Compose the
  // backend host is the service name `api`.
  const base = process.env.FASTAPI_BASE_URL || "http://api:8000";
  const incoming = new URL(request.url);
  const target =
    `${base}/${path.map(encodeURIComponent).join("/")}${incoming.search}`;

  const headers = new Headers();
  const jar = await cookies();
  // The login route stored the JWT in this HTTP-only cookie.
  const sessionToken = jar.get("books_mcp_access_token")?.value;
  for (const key of ["content-type", "accept", "authorization"]) {
    const value = request.headers.get(key);
    if (value) headers.set(key, value);
  }
  if (!headers.has("authorization") && sessionToken) {
    headers.set("authorization", `Bearer ${sessionToken}`);
  }

  try {
    const response = await fetch(target, {
      method: request.method,
      headers,
      body: ["GET", "HEAD"].includes(request.method)
        ? undefined
        : await request.arrayBuffer(),
      cache: "no-store",
    });

    return new Response(response.body, {
      status: response.status,
      headers: {
        "content-type":
          response.headers.get("content-type") || "application/json",
        "cache-control": "no-store",
      },
    });
  } catch {
    return NextResponse.json(
      { detail: "Could not connect to the FastAPI backend." },
      { status: 502 },
    );
  }
}

// One handler serves every HTTP method.
export {
  proxy as GET,
  proxy as POST,
  proxy as PATCH,
  proxy as PUT,
  proxy as DELETE,
};
