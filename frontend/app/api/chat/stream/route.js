/**
 * Streaming proxy for the simple Gemini chat:  POST /api/chat/stream -> FastAPI /llm/chat/stream
 *
 * Validates the message, forwards it, and passes the NDJSON stream straight through
 * (no buffering).
 */
import { cookies } from "next/headers";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request) {
  const baseUrl = process.env.FASTAPI_BASE_URL;

  if (!baseUrl) {
    return Response.json(
      { error: "FASTAPI_BASE_URL is not configured in the frontend container." },
      { status: 500 },
    );
  }

  let body;
  try {
    body = await request.text();
    const parsed = JSON.parse(body);
    if (
      !parsed ||
      typeof parsed.message !== "string" ||
      parsed.message.trim().length === 0 ||
      parsed.message.length > 10000
    ) {
      return Response.json(
        { error: "message must be a non-empty string of at most 10000 characters." },
        { status: 400 },
      );
    }
  } catch {
    return Response.json({ error: "Request body must be valid JSON." }, { status: 400 });
  }

  const jar = await cookies();
  const token = jar.get("books_mcp_access_token")?.value;
  const upstreamHeaders = {
    "Content-Type": "application/json",
    Accept: "application/x-ndjson",
  };
  if (token) upstreamHeaders.Authorization = `Bearer ${token}`;

  let upstream;
  try {
    upstream = await fetch(
      `${baseUrl.replace(/\/+$/, "")}/llm/chat/stream`,
      {
        method: "POST",
        headers: upstreamHeaders,
        body,
        cache: "no-store",
        signal: request.signal,
      },
    );
  } catch (error) {
    console.error("Unable to reach FastAPI:", error);
    return Response.json(
      { error: "Unable to connect to FastAPI. Check that the backend is running on port 8000." },
      { status: 502 },
    );
  }

  if (!upstream.ok) {
    const details = await upstream.text().catch(() => "");
    return Response.json(
      { error: "FastAPI rejected the streaming request.", details },
      { status: upstream.status },
    );
  }

  if (!upstream.body) {
    return Response.json({ error: "FastAPI returned no response stream." }, { status: 502 });
  }

  // Returning `upstream.body` lets the browser receive text while Gemini is still generating it.
  // Pass the original stream through instead of buffering the full response.
  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") || "application/x-ndjson",
      "Cache-Control": "no-cache, no-transform",
      // Tells reverse proxies such as nginx not to buffer the stream.
      "X-Accel-Buffering": "no",
    },
  });
}
