/**
 * A public link, fetched safely and converted once. Results are cached by
 * link for 24 hours, so a link shared ten thousand times converts once;
 * failures are never cached. Uploaded files never pass through here.
 */

import { unstable_cache } from "next/cache";
import { friendlyError } from "../engine-errors";
import { LinkError, fetchPublicDocument } from "./link-fetch";

const API = process.env.PAPYRUS_API_URL ?? "http://127.0.0.1:8787";
// The same ceiling as uploads, so a link cannot be used to send the
// engine something an upload could not.
const MAX_BYTES = Number(process.env.PAPYRUS_MAX_UPLOAD_BYTES ?? 25 * 1024 * 1024);
/** How long a converted public link is cached. /privacy states this value. */
export const LINK_CACHE_HOURS = 24;
const LINK_CACHE_SECONDS = LINK_CACHE_HOURS * 60 * 60;

export type LinkConversion = {
  link: string;
  finalUrl: string;
  filename: string;
  format: string;
  title: string | null;
  markdown: string;
  wordCount: number;
  headline: string | null;
  baseline: string | null;
  recovered: Record<string, number>;
  convertedAt: string;
};

export type LinkOutcome =
  | { ok: true; result: LinkConversion }
  | { ok: false; code: string; message: string; retryAfter?: number };

/** Seconds from an engine's Retry-After: 60 when missing or unusable, between 1 and 600. */
export function retryAfterSeconds(header: string | null): number {
  const seconds = Number(header);
  return Number.isFinite(seconds) && seconds > 0 ? Math.min(600, Math.ceil(seconds)) : 60;
}

async function convertUncached(link: string, client: string | null): Promise<LinkConversion> {
  const fetched = await fetchPublicDocument(new URL(link), { maxBytes: MAX_BYTES });

  const form = new FormData();
  form.append("file", new Blob([fetched.bytes as BlobPart]), fetched.filename);
  form.append("images", "placeholder");
  form.append("include", "compare");
  const headers: Record<string, string> = {};
  if (process.env.PAPYRUS_ENGINE_KEY) headers["x-papyrus-key"] = process.env.PAPYRUS_ENGINE_KEY;
  if (client) headers["x-papyrus-client"] = client;

  let response: Response;
  try {
    response = await fetch(`${API}/v1/convert`, { method: "POST", body: form, headers, cache: "no-store" });
  } catch {
    throw new LinkError("The converter is not reachable right now. Try again in a minute.", "upstream");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 429) {
      throw new LinkError(
        "Too many conversions from here — try again in a minute.",
        "rate_limited",
        retryAfterSeconds(response.headers.get("retry-after")),
      );
    }
    throw new LinkError(body.error ? friendlyError(body.code, body.error) : "The file could not be converted.", "upstream");
  }
  return {
    link,
    finalUrl: fetched.url.toString(),
    filename: fetched.filename,
    format: body.format ?? fetched.kind,
    title: body.title ?? null,
    markdown: body.markdown ?? "",
    wordCount: body.word_count ?? 0,
    headline: body.headline ?? null,
    baseline: body.baseline ?? null,
    recovered: body.recovered ?? {},
    convertedAt: new Date().toISOString(),
  };
}

export async function convertLink(link: string, client: string | null): Promise<LinkOutcome> {
  try {
    const cached = unstable_cache(() => convertUncached(link, client), ["link-conversion-v1", link], {
      revalidate: LINK_CACHE_SECONDS,
    });
    return { ok: true, result: await cached() };
  } catch (error) {
    if (error instanceof LinkError) {
      return { ok: false, code: error.code, message: error.message, ...(error.retryAfter ? { retryAfter: error.retryAfter } : {}) };
    }
    return { ok: false, code: "error", message: "Something went wrong converting that link." };
  }
}

/** Link-preview crawlers get a page that does not trigger a conversion. */
export function isPreviewBot(userAgent: string | null): boolean {
  return /bot|crawl|spider|facebookexternalhit|slack|discord|whatsapp|telegram|embedly|preview|linkedin|skype|vkshare|pinterest/i.test(
    userAgent ?? "",
  );
}
