import { cookies } from "next/headers";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const MAX_MESSAGE_LENGTH = 2000;

/**
 * Same-origin streaming proxy for the authenticated FastAPI Book Agent.
 * The JWT is read only on the server from its HTTP-only cookie.
 */
export async function POST(request) {
  const baseUrl = process.env.FASTAPI_BASE_URL;

  if (!baseUrl) {
    return Response.json(
      { detail: "FASTAPI_BASE_URL is not configured in the frontend container." },
      { status: 500 },
    );
  }

  let payload;
  try {
    payload = await request.json();
  } catch {
    return Response.json(
      { detail: "Request body must be valid JSON." },
      { status: 400 },
    );
  }

  if (
    !payload ||
    typeof payload.message !== "string" ||
    payload.message.trim().length === 0 ||
    payload.message.length > MAX_MESSAGE_LENGTH
  ) {
    return Response.json(
      { detail: `message must be a non-empty string of at most ${MAX_MESSAGE_LENGTH} characters.` },
      { status: 400 },
    );
  }

  const jar = await cookies();
  // Read the JWT from the HTTP-only cookie on the SERVER. Browser JavaScript never sees it.
  const token = jar.get("books_mcp_access_token")?.value;
  if (!token) {
    return Response.json(
      { detail: "Your session has expired. Please sign in again." },
      { status: 401 },
    );
  }

  let upstream;
  try {
    upstream = await fetch(
      `${baseUrl.replace(/\/+$/, "")}/api/v1/agents/book/chat/stream`,
      {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({
          message: payload.message.trim(),
          ...(payload.conversation_id
            ? { conversation_id: payload.conversation_id }
            : {}),
        }),
        cache: "no-store",
        signal: request.signal,
      },
    );
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    console.error("Unable to reach FastAPI Book Agent stream:", error);
    return Response.json(
      { detail: "Unable to connect to the Book Agent. Check that the backend is running." },
      { status: 502 },
    );
  }

  if (!upstream.ok) {
    const contentType = upstream.headers.get("content-type") || "";
    const details = contentType.includes("application/json")
      ? await upstream.json().catch(() => ({}))
      : { detail: await upstream.text().catch(() => "FastAPI rejected the streaming request.") };

    return Response.json(details, { status: upstream.status });
  }

  if (!upstream.body) {
    return Response.json(
      { detail: "FastAPI returned no response stream." },
      { status: 502 },
    );
  }

  // Forward the upstream stream directly; do not buffer it into a full string.
  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "Content-Type": upstream.headers.get("content-type") || "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      "X-Accel-Buffering": "no",
    },
  });
}
