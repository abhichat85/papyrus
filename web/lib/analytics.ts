import { track as vercelTrack } from "@vercel/analytics";

/**
 * The events the site measures, and nothing else. Vercel Web Analytics is
 * cookieless (no banner needed) and stores no personal data; custom events
 * are recorded on Vercel's Pro plan, page views on any plan.
 *
 *   file_converted   a file dropped on the converter (format, size bucket)
 *   url_converted    a public link converted (source domain, format, view)
 *   copied_for_ai    Markdown copied out of the converter
 *   share_created    a before/after share link built
 *   tool_used        a free tool used, once per page view (slug)
 *   sponsor_clicked  a sponsor link followed (sponsor, slot)
 */
/**
 * Every event name with the property names it carries. /privacy builds its
 * list from this, so a new event cannot ship without being disclosed there.
 */
export const EVENTS = {
  file_converted: ["format", "size"],
  url_converted: ["domain", "format", "view"],
  copied_for_ai: ["source", "format"],
  share_created: ["format"],
  tool_used: ["slug"],
  sponsor_clicked: ["sponsor", "slot"],
} as const;

export type EventName = keyof typeof EVENTS;
export const EVENT_NAMES = Object.keys(EVENTS) as EventName[];

/** Exactly the properties `EVENTS` declares for this event, so an undisclosed one fails tsc. */
type EventProperties<N extends EventName> = { [K in (typeof EVENTS)[N][number]]: string | number | boolean };

export function track<N extends EventName>(name: N, properties: EventProperties<N>) {
  try {
    vercelTrack(name, properties);
  } catch {
    // Analytics must never break the page.
  }
}

/** Coarse on purpose: enough to see what people convert, never the file. */
export function sizeBucket(bytes: number): string {
  if (bytes < 100 * 1024) return "<100KB";
  if (bytes < 1024 * 1024) return "100KB-1MB";
  if (bytes < 5 * 1024 * 1024) return "1-5MB";
  return ">5MB";
}
