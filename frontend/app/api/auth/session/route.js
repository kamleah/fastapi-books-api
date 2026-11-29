/**
 * GET /api/auth/session: is the visitor logged in? Reads the cookie and decodes the
 * token for display (the backend still verifies it on every request).
 */
import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export const dynamic = "force-dynamic";

export async function GET() {
  const jar = await cookies();
  const token = jar.get("books_mcp_access_token")?.value;
  if (!token) return NextResponse.json({ authenticated: false });

  // Decode only for UI display. This does NOT verify the JWT signature;
  // every protected backend request is still verified by the backend.
  let user = null;
  let expiresAt = null;
  try {
    const claims = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    user = {
      id: typeof claims.sub === "string" ? claims.sub : null,
      email: typeof claims.email === "string" ? claims.email : null,
    };
    expiresAt = Number.isFinite(claims.exp) ? claims.exp : null;
    if (expiresAt && expiresAt <= Date.now() / 1000) {
      return NextResponse.json({ authenticated: false });
    }
  } catch {
    return NextResponse.json({ authenticated: false });
  }

  return NextResponse.json({ authenticated: true, user, expiresAt });
}
