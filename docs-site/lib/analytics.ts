import { track as vercelTrack } from "@vercel/analytics";

/**
 * The one event the docs site measures, in the shape of the web site's
 * `EVENTS` (web/lib/analytics.ts): the event name with the property names
 * it carries. `page` is the page's slug, never a URL, query or fragment.
 */
export const EVENTS = {
  docs_viewed: ["page"],
} as const;

export type EventName = keyof typeof EVENTS;
type EventProperties<N extends EventName> = { [K in (typeof EVENTS)[N][number]]: string };

export function track<N extends EventName>(name: N, properties: EventProperties<N>) {
  try {
    // The same queue <Analytics /> sets up, in case this runs first on a
    // fresh load: the event waits in window.vaq for the script.
    window.va ??= (event, properties) => {
      (window.vaq ??= []).push([event, properties]);
    };
    vercelTrack(name, properties);
  } catch {
    // Analytics must never break the page.
  }
}

/**
 * The `page` property of `docs_viewed`: the slug of a page the docs
 * actually have, or null. Only a resolved page is reported, so whatever
 * someone types or pastes into the address bar never reaches analytics.
 */
export function viewedPage(
  source: { getPage: (slugs?: string[]) => { slugs: string[] } | undefined },
  slugs: string[] | undefined,
): string | null {
  if (!slugs?.length) return null;
  const page = source.getPage(slugs);
  return page ? page.slugs.join("/") : null;
}

/**
 * `beforeSend` for Vercel Analytics: an event (page view or custom) is
 * sent only from a known page, and only with that page's path; the query
 * and fragment are dropped. A 404 for a pasted path sends nothing.
 */
export function analyticsEvent<E extends { type: string; url: string }>(event: E, knownPaths: Set<string>): E | null {
  let url: URL;
  try {
    url = new URL(event.url);
  } catch {
    return null;
  }
  if (!knownPaths.has(url.pathname)) return null;
  return { ...event, url: `${url.origin}${url.pathname}` };
}
