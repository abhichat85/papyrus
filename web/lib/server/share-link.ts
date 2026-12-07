/**
 * The share link for a conversion this site has just run.
 *
 * A signed token proves only that this server signed it, so the server must
 * sign nothing but its own conversions. It used to sign any card a browser
 * posted to /api/share, and anyone could put their own words on a
 * Papyrus-branded page and link preview ("your account is suspended,
 * re-verify at ..."). Now /api/convert builds the card from the engine's
 * answer and signs it before replying; no route accepts a card from outside.
 */

import "server-only";
import { buildPayload, parseSharePayload } from "@/lib/share";
import { MAX_SIGNED_TOKEN_LENGTH, encodeToken, shareSecret } from "@/lib/server/share-token";

/** The fields of /v1/convert's answer that a card is made from. */
type Conversion = {
  filename?: unknown;
  format?: unknown;
  title?: unknown;
  headline?: unknown;
  baseline?: unknown;
  markdown?: unknown;
  recovered?: unknown;
};

const DEFAULT_HEADLINE = "Structure preserved, provenance attached.";

/** `/s/<token>`, or null when this server cannot sign or the answer has no Markdown to show. */
export function sharePath(conversion: Conversion, env: Record<string, string | undefined> = process.env): string | null {
  const secret = shareSecret(env);
  if (!secret) return null;
  if (typeof conversion.markdown !== "string" || typeof conversion.filename !== "string") return null;

  const recovered: Record<string, number> = {};
  if (conversion.recovered && typeof conversion.recovered === "object") {
    for (const [key, value] of Object.entries(conversion.recovered)) {
      if (typeof value === "number" && Number.isFinite(value)) recovered[key] = value;
    }
  }
  const payload = buildPayload({
    filename: conversion.filename,
    format: typeof conversion.format === "string" ? conversion.format : "",
    title: typeof conversion.title === "string" ? conversion.title : null,
    headline: typeof conversion.headline === "string" && conversion.headline ? conversion.headline : DEFAULT_HEADLINE,
    baseline: typeof conversion.baseline === "string" ? conversion.baseline : "",
    markdown: conversion.markdown,
    recovered,
  });
  // The share page reads a card back through the same check; never sign one it would refuse.
  if (!parseSharePayload(payload)) return null;
  const token = encodeToken(payload, secret);
  // buildPayload caps the excerpts, so this should not happen; a link that
  // some clients silently truncate is worse than no link.
  return token.length > MAX_SIGNED_TOKEN_LENGTH ? null : `/s/${token}`;
}
