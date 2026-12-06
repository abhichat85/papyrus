import { NextRequest, NextResponse } from "next/server";
import { parseSharePayload } from "@/lib/share";
import { MAX_SIGNED_TOKEN_LENGTH, encodeToken, shareSecret } from "@/lib/server/share-token";

/**
 * Turn a comparison into a signed share token (lib/server/share-token.ts).
 *
 * The token *is* the data — gzipped JSON in base64url, plus its signature.
 * We keep no database or file copy, so a link keeps working forever without
 * one. (The excerpt is in the URL, so request logs can record it; see
 * docs/privacy-evidence.md.)
 */

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  const secret = shareSecret();
  if (!secret) {
    // Production without SHARE_SECRET or AUTH_SECRET: an unsigned link could be forged, so none is made.
    return NextResponse.json(
      { error: "Share links are not set up on this server.", code: "share_unavailable" },
      { status: 503 },
    );
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Send the card payload as JSON.", code: "bad_request" }, { status: 400 });
  }

  const payload = parseSharePayload(body);
  if (!payload) {
    return NextResponse.json({ error: "That payload is not a complete share card.", code: "bad_request" }, { status: 400 });
  }

  const token = encodeToken(payload, secret);
  if (token.length > MAX_SIGNED_TOKEN_LENGTH) {
    // Shouldn't happen — buildPayload caps the excerpts — but a link that
    // some clients silently truncate is worse than a clear refusal.
    return NextResponse.json(
      { error: "That excerpt is too large to fit in a link.", code: "too_large" },
      { status: 413 },
    );
  }

  return NextResponse.json({ token, path: `/s/${token}` });
}
