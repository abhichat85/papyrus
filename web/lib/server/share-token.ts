/**
 * Share tokens: the card's payload, gzipped and base64url'd, then signed.
 *
 * The token *is* the data, so no database or file copy is kept (see
 * lib/share.ts). Signing is what stops anyone from writing their own
 * "conversion" into a link on the site's domain: the token is
 * `<payload>.<signature>`, the signature an HMAC-SHA256 of the payload under
 * a server secret, checked in constant time. A token without a valid
 * signature is treated as not found.
 *
 * The secret is SHARE_SECRET, or AUTH_SECRET when that is the only one set.
 * In production with neither, shares are refused rather than issued
 * unsigned. Development and tests use a fixed secret that is never deployed.
 */

import "server-only";
import { createHmac, timingSafeEqual } from "node:crypto";
import { gunzipSync, gzipSync } from "node:zlib";
import { MAX_TOKEN_LENGTH, parseSharePayload, type SharePayload } from "@/lib/share";

/** Development and tests only; production never falls back to it. */
const DEV_SECRET = "papyrus-share-dev-only-secret-never-deployed";
/** Separates share signatures from anything else signed with AUTH_SECRET. */
const PURPOSE = "papyrus-share-v1.";
/** base64url length of a 32-byte HMAC-SHA256. */
const SIGNATURE_LENGTH = 43;
/** A payload larger than this once unzipped is not one buildPayload made. */
const MAX_JSON_BYTES = 64 * 1024;

/** The longest signed token: the payload budget, a dot, the signature. */
export const MAX_SIGNED_TOKEN_LENGTH = MAX_TOKEN_LENGTH + 1 + SIGNATURE_LENGTH;

type Env = Record<string, string | undefined>;

/** The signing secret, or null when this deployment cannot sign (production with no secret set). */
export function shareSecret(env: Env = process.env): string | null {
  const secret = env.SHARE_SECRET?.trim() || env.AUTH_SECRET?.trim();
  if (secret) return secret;
  return env.NODE_ENV === "production" ? null : DEV_SECRET;
}

function sign(body: string, secret: string): string {
  return createHmac("sha256", secret).update(PURPOSE + body).digest("base64url");
}

export function encodeToken(payload: SharePayload, secret: string): string {
  const body = gzipSync(Buffer.from(JSON.stringify(payload), "utf8")).toString("base64url");
  return `${body}.${sign(body, secret)}`;
}

/** The payload, or null for anything unsigned, tampered with, malformed or incomplete. */
export function decodeToken(token: string, secret: string | null): SharePayload | null {
  if (!secret || token.length > MAX_SIGNED_TOKEN_LENGTH) return null;
  const dot = token.lastIndexOf(".");
  if (dot <= 0) return null;
  const body = token.slice(0, dot);
  const given = Buffer.from(token.slice(dot + 1), "utf8");
  const expected = Buffer.from(sign(body, secret), "utf8");
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return null;
  try {
    const json = gunzipSync(Buffer.from(body, "base64url"), { maxOutputLength: MAX_JSON_BYTES }).toString("utf8");
    return parseSharePayload(JSON.parse(json));
  } catch {
    return null;
  }
}
