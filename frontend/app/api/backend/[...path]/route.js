import { cookies } from "next/headers";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

async function proxy(request, context) {
  const { path = [] } = await context.params;
  const base = process.env.FASTAPI_BASE_URL || "http://api:8000";
  const incoming = new URL(request.url);
  const target =
    `${base}/${path.map(encodeURIComponent).join("/")}${incoming.search}`;

  const headers = new Headers();
  const jar = await cookies();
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

export {
  proxy as GET,
  proxy as POST,
  proxy as PATCH,
  proxy as PUT,
  proxy as DELETE,
};
