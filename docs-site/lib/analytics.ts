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

/** `/guides/ci?x=1#y` → `guides/ci`; the root is `index`. */
export function pageOf(pathname: string): string {
  const path = pathname.split(/[?#]/)[0].replace(/^\/+|\/+$/g, "");
  return path || "index";
}
