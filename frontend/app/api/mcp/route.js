import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const COOKIE_NAME = "books_mcp_access_token";

export async function POST(request) {
  const jar = await cookies();
  const token = jar.get(COOKIE_NAME)?.value;
  if (!token) {
    return NextResponse.json({ detail: "Please sign in before using MCP." }, { status: 401 });
  }

  const base = process.env.FASTAPI_BASE_URL || "http://api:8000";
  const incoming = new URL(request.url);
  const target = `${base.replace(/\/+$/, "")}/mcp/${incoming.search}`;

  const headers = new Headers({
    Authorization: `Bearer ${token}`,
    Accept: request.headers.get("accept") || "application/json, text/event-stream",
    "Content-Type": request.headers.get("content-type") || "application/json",
  });
  for (const name of ["mcp-session-id", "mcp-protocol-version", "last-event-id"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  try {
    const upstream = await fetch(target, {
      method: "POST",
      headers,
      body: await request.arrayBuffer(),
      cache: "no-store",
      signal: request.signal,
    });

    const responseHeaders = new Headers();
    for (const name of ["content-type", "mcp-session-id", "mcp-protocol-version", "www-authenticate", "retry-after"]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    responseHeaders.set("Cache-Control", "no-store");
    responseHeaders.set("X-Accel-Buffering", "no");

    return new Response(upstream.body, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return NextResponse.json({ detail: "Could not connect to the MCP HTTP endpoint." }, { status: 502 });
  }
}
