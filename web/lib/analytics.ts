import { SITE_PATHS } from "./site-paths";

/**
 * The events the site measures, and nothing else. They go to PostHog
 * (PostHog Cloud, US region unless NEXT_PUBLIC_POSTHOG_HOST says otherwise)
 * through the site's own /ingest path, as anonymous events: no cookie, no
 * localStorage, no person profile, and an id that lives only in this page
 * load's memory. With NEXT_PUBLIC_POSTHOG_KEY (or PostHog's own name for it, NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN) unset, nothing is sent at all.
 *
 * No event carries a file name, a URL, a domain or any content. Sponsors
 * are the only named values, and they are the site's own advertisers.
 *
 * Every event name with the property names it carries. /privacy builds its
 * list from this, so a new event cannot ship without being disclosed there.
 */
export const EVENTS = {
  // A file started converting, finished, or failed (format family, size band).
  conversion_started: ["format", "size", "entry"],
  conversion_completed: ["format", "size", "duration", "outcome", "entry", "signed_in"],
  conversion_failed: ["format", "size", "code", "entry"],
  // Markdown copied or downloaded; a ZIP of results downloaded.
  output_copied: ["source", "format"],
  output_downloaded: ["kind", "format"],
  batch_started: ["files", "entry"],
  batch_completed: ["files", "failed", "entry"],
  zip_downloaded: ["kind", "files"],
  // A public link converted on its own page; a share link built; a tool used.
  url_converted: ["format", "view"],
  share_created: ["format"],
  tool_used: ["slug"],
  sponsor_clicked: ["sponsor", "slot"],
  // Sent by the docs site, which mirrors this shape.
  docs_viewed: ["page"],
  // Fired server-side when a key is issued.
  api_key_created: ["plan"],
} as const;

export type EventName = keyof typeof EVENTS;
export const EVENT_NAMES = Object.keys(EVENTS) as EventName[];

/** Exactly the properties `EVENTS` declares for this event, so an undisclosed one fails tsc. */
type EventProperties<N extends EventName> = { [K in (typeof EVENTS)[N][number]]: string | number | boolean };
type Properties = Record<string, string | number | boolean>;

/** PostHog Cloud's US ingestion host, used when NEXT_PUBLIC_POSTHOG_HOST is unset. */
export const DEFAULT_POSTHOG_HOST = "https://us.i.posthog.com";
/** Same-origin capture path; next.config.ts rewrites it to PostHog's /i/v0/e/. */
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

/** A random id, in memory only, for the events of one page load (or one server event). */
function randomId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

// Module memory, never storage: a full page load starts a new id, a
// client-side navigation keeps it, and nothing links two page loads.
let pageLoadId: string | null = null;

/**
 * One capture request body. `$process_person_profile: false` makes the
 * event anonymous (no person profile); `$geoip_disable` asks PostHog not
 * to derive a location from the network address. The page, when there is
 * one, is only the reduced address (`analyticsUrl`). Nothing else is added:
 * no title, no referrer, no screen size, no user agent property.
 */
export function captureBody(key: string, event: string, distinctId: string, properties: Properties, address?: string) {
  const page: Properties = {};
  if (address !== undefined) {
    page.$current_url = address;
    page.$pathname = new URL(address).pathname;
  }
  return {
    api_key: key,
    event,
    distinct_id: distinctId,
    properties: { ...properties, ...page, $process_person_profile: false, $geoip_disable: true },
  };
}

/** Sends one event from the browser, reduced to the page's own path. Never throws. */
function capture(event: string, properties: Properties) {
  try {
    const key = process.env.NEXT_PUBLIC_POSTHOG_KEY || process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
    if (!key || typeof window === "undefined") return;
    const address = analyticsUrl(window.location.href);
    if (!address) return;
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

export function track<N extends EventName>(name: N, properties: EventProperties<N>) {
  capture(name, properties);
}

/** A page view of the current page, by its reduced address. */
export function trackPageview() {
  capture("$pageview", {});
}

/**
 * The same, sent from the server straight to PostHog (for events with no
 * page to fire them, like a key being issued): POSTHOG_KEY, or the public
 * key, and a fresh random id per event, so server events link to nothing.
 * No page address. Gives up after two seconds. Never throws.
 */
export async function trackServer<N extends EventName>(name: N, properties: EventProperties<N>): Promise<void> {
  try {
    const key = process.env.POSTHOG_KEY || process.env.NEXT_PUBLIC_POSTHOG_KEY || process.env.NEXT_PUBLIC_POSTHOG_PROJECT_TOKEN;
    if (!key) return;
    const host = posthogHost(process.env.POSTHOG_HOST || process.env.NEXT_PUBLIC_POSTHOG_HOST);
    await fetch(`${host}/i/v0/e/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(captureBody(key, name, randomId(), properties)),
      signal: AbortSignal.timeout(2000),
    });
  } catch {
    // Analytics must never break the action that sent it.
  }
}

/** Coarse on purpose: enough to see what people convert, never the file. */
export function sizeBucket(bytes: number): string {
  if (bytes < 100 * 1024) return "<100KB";
  if (bytes < 1024 * 1024) return "100KB-1MB";
  if (bytes < 5 * 1024 * 1024) return "1-5MB";
  return ">5MB";
}

export type DurationBand = "<1s" | "1-5s" | "5-20s" | ">20s";

/** How long a conversion took, in four bands. */
export function durationBand(ms: number): DurationBand {
  if (ms < 1000) return "<1s";
  if (ms < 5000) return "1-5s";
  if (ms < 20000) return "5-20s";
  return ">20s";
}

// The engine's format ids (src/papyrus/detect.py FORMATS) by extension. A
// file's name never leaves the browser; only the family it maps to does.
const FORMAT_BY_EXTENSION: Record<string, string> = {};
const FAMILIES: Record<string, string> = {
  pdf: ".pdf",
  docx: ".docx .docm",
  pptx: ".pptx .pptm",
  xlsx: ".xlsx .xlsm",
  epub: ".epub",
  zip: ".zip",
  html: ".html .htm .xhtml",
  xml: ".xml .rss .atom .svg",
  json: ".json",
  jsonl: ".jsonl .ndjson",
  csv: ".csv",
  tsv: ".tsv .tab",
  ipynb: ".ipynb",
  eml: ".eml",
  rtf: ".rtf",
  markdown: ".md .markdown .mdx",
  image: ".png .jpg .jpeg .gif .bmp .tif .tiff .webp",
  text: ".txt .text .log .rst .srt .vtt",
  code: ".py .pyi .js .mjs .cjs .jsx .ts .tsx .go .rs .rb .php .java .kt .swift .c .h .cc .cpp .hpp .cs .sh .bash .zsh .fish .ps1 .sql .r .jl .lua .pl .scala .dart .ex .exs .erl .hs .clj .vim .yaml .yml .toml .ini .cfg .env .dockerfile .tf .hcl .graphql .gql .proto .css .scss .less .vue .svelte .make .gradle",
};
for (const [format, extensions] of Object.entries(FAMILIES)) {
  for (const extension of extensions.split(" ")) FORMAT_BY_EXTENSION[extension] = format;
}

/** The engine's format id for a file, from its extension alone; "other" when unknown. Never the name. */
export function formatFromName(name: string): string {
  const dot = name.lastIndexOf(".");
  if (dot < 0) return "other";
  return FORMAT_BY_EXTENSION[name.slice(dot).toLowerCase()] ?? "other";
}

const OWNED = new RegExp(`^(?:${SITE_PATHS})`);

/**
 * The address analytics may record for a page view or event: the site's
 * own page path and nothing else. The link trick claims every path the
 * site does not own (SITE_PATHS), so such a path is a converted address
 * and becomes `/[link]`; a share link's path carries its excerpt and
 * becomes `/s/[token]`. Query strings and fragments are always dropped.
 * Null when the address cannot be parsed, so nothing is sent.
 */
export function analyticsUrl(address: string): string | null {
  let url: URL;
  try {
    url = new URL(address);
  } catch {
    return null;
  }
  const path = url.pathname.replace(/^\/+/, "");
  if (path === "") return `${url.origin}/`;
  if (path.startsWith("s/")) return `${url.origin}/s/[token]`;
  if (!OWNED.test(path)) return `${url.origin}/[link]`;
  return `${url.origin}/${path}`;
}
