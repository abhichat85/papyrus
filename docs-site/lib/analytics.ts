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
type Properties = Record<string, string | boolean>;

/**
 * Transport, as on the web site: PostHog's capture API through this site's
 * own /ingest path (next.config.ts), as anonymous events with no cookie, no
 * storage and an id held only in this page load's memory. With
 * NEXT_PUBLIC_POSTHOG_KEY unset, nothing is sent at all.
 */
export const DEFAULT_POSTHOG_HOST = "https://us.i.posthog.com";
export const CAPTURE_PATH = "/ingest/i/v0/e";

/** The ingestion host from an env value: an https origin, else PostHog's US host. */
export function posthogHost(value: string | undefined): string {
  try {
    const url = new URL(value || DEFAULT_POSTHOG_HOST);
    return url.protocol === "https:" ? url.origin : DEFAULT_POSTHOG_HOST;
  } catch {
    return DEFAULT_POSTHOG_HOST;
  }
}

let pageLoadId: string | null = null;

function randomId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

/** One capture request body: anonymous, no location lookup, only the page's own path. */
export function captureBody(key: string, event: string, distinctId: string, properties: Properties, address: string) {
  return {
    api_key: key,
    event,
    distinct_id: distinctId,
    properties: {
      ...properties,
      $current_url: address,
      $pathname: new URL(address).pathname,
      $process_person_profile: false,
      $geoip_disable: true,
    },
  };
}

/** Sends one event for `address`, already reduced to a known page. Never throws. */
function capture(event: string, properties: Properties, address: string) {
  try {
    const key = process.env.NEXT_PUBLIC_POSTHOG_KEY || process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
    if (!key) return;
    pageLoadId ??= randomId();
    fetch(CAPTURE_PATH, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(captureBody(key, event, pageLoadId, properties, address)),
      keepalive: true,
      credentials: "omit",
    }).catch(() => {});
  } catch {
    // Analytics must never break the page.
  }
}

/**
 * Sends a custom event from the current page. Only rendered for a page the
 * docs have (`viewedPage`), so the path is a real page; query and fragment
 * are dropped.
 */
export function track<N extends EventName>(name: N, properties: EventProperties<N>) {
  try {
    capture(name, properties, `${window.location.origin}${window.location.pathname}`);
  } catch {
    // Analytics must never break the page.
  }
}

/** A page view, sent only from a known page (`pageAddress`). */
export function trackPageview(knownPaths: Set<string>) {
  try {
    const address = pageAddress(window.location.href, knownPaths);
    if (address) capture("$pageview", {}, address);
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
 * The address a page view may record: the page's origin and path, only
 * for a known page; the query and fragment are dropped. A 404 for a pasted
 * path gives null, and nothing is sent.
 */
export function pageAddress(address: string, knownPaths: Set<string>): string | null {
  let url: URL;
  try {
    url = new URL(address);
  } catch {
    return null;
  }
  if (!knownPaths.has(url.pathname)) return null;
  return `${url.origin}${url.pathname}`;
}
