/**
 * Fetch a public document from a link a visitor typed — safely.
 *
 * The site fetches addresses chosen by strangers, so it must never be
 * turned into a way to reach anything that is not on the public internet
 * (server-side request forgery). The rules:
 *
 * - http and https only, on the standard ports 80 and 443;
 * - every address the host name resolves to must be public — loopback,
 *   private, link-local, cloud metadata, carrier-grade NAT, multicast and
 *   reserved ranges are refused, IPv4 and IPv6 alike;
 * - the check runs inside the DNS lookup the connection itself uses, so a
 *   name cannot pass the check and then resolve somewhere else to connect
 *   (DNS rebinding);
 * - at most three redirects, each checked again;
 * - never the site's own hosts (its domain, the docs, the engine), so a
 *   link cannot make the site fetch itself, and a request carrying this
 *   fetcher's User-Agent is refused by the link routes for the same reason;
 * - the status, type and declared size are judged from the headers, before
 *   any of the body is read; the size cap is enforced again while streaming;
 * - a deadline for the whole fetch, across every redirect, besides the idle
 *   timeout; no cookies or credentials, and an honest User-Agent;
 * - only document types Papyrus converts.
 */

import { lookup as dnsLookup, type LookupAddress } from "node:dns";
import http from "node:http";
import https from "node:https";
import { isIP } from "node:net";
import { LINK_MAX_REDIRECTS, LINK_TIMEOUT_SECONDS } from "../limits";

export class LinkError extends Error {
  constructor(
    message: string,
    readonly code:
      | "bad_link"
      | "blocked"
      | "too_large"
      | "timeout"
      | "unsupported"
      | "upstream"
      | "not_found"
      | "rate_limited"
      | "starting"
      | "too_many_redirects",
    /** Seconds to wait, for rate_limited and starting. */
    readonly retryAfter?: number,
  ) {
    super(message);
  }
}

// ── which addresses are public ───────────────────────────────────────

function ipv4ToInt(ip: string): number {
  return ip.split(".").reduce((acc, part) => (acc << 8) + Number(part), 0) >>> 0;
}

const BLOCKED_V4: [string, number][] = [
  ["0.0.0.0", 8], // "this network"
  ["10.0.0.0", 8], // private
  ["100.64.0.0", 10], // carrier-grade NAT
  ["127.0.0.0", 8], // loopback
  ["169.254.0.0", 16], // link-local, including cloud metadata 169.254.169.254
  ["172.16.0.0", 12], // private
  ["192.0.0.0", 24], // IETF protocol assignments
  ["192.0.2.0", 24], // documentation
  ["192.88.99.0", 24], // 6to4 relay
  ["192.168.0.0", 16], // private
  ["198.18.0.0", 15], // benchmarking
  ["198.51.100.0", 24], // documentation
  ["203.0.113.0", 24], // documentation
  ["224.0.0.0", 4], // multicast
  ["240.0.0.0", 4], // reserved, and 255.255.255.255
];

function isPublicV4(ip: string): boolean {
  const value = ipv4ToInt(ip);
  return !BLOCKED_V4.some(([base, bits]) => {
    const mask = bits === 0 ? 0 : (~0 << (32 - bits)) >>> 0;
    return (value & mask) === (ipv4ToInt(base) & mask);
  });
}

function expandV6(ip: string): number[] | null {
  let address = ip.toLowerCase().split("%")[0];
  // An embedded IPv4 tail, as in ::ffff:192.168.0.1.
  const v4 = /(\d+\.\d+\.\d+\.\d+)$/.exec(address);
  if (v4) {
    const n = ipv4ToInt(v4[1]);
    address = address.slice(0, -v4[1].length) + `${(n >>> 16).toString(16)}:${(n & 0xffff).toString(16)}`;
  }
  const [head, tail] = address.split("::");
  const parse = (part: string) => (part ? part.split(":").map((h) => parseInt(h, 16)) : []);
  const left = parse(head);
  const right = tail === undefined ? [] : parse(tail);
  const missing = 8 - left.length - right.length;
  if (missing < 0 || (tail === undefined && missing !== 0)) return null;
  const groups = [...left, ...Array(missing).fill(0), ...right];
  return groups.length === 8 && groups.every((g) => Number.isInteger(g) && g >= 0 && g <= 0xffff) ? groups : null;
}

function isPublicV6(ip: string): boolean {
  const g = expandV6(ip);
  if (!g) return false;
  if (g.every((x) => x === 0)) return false; // ::
  if (g.slice(0, 7).every((x) => x === 0) && g[7] === 1) return false; // ::1
  // IPv4-mapped (::ffff:a.b.c.d) and IPv4-compatible: judge the IPv4 inside.
  if (g.slice(0, 5).every((x) => x === 0) && (g[5] === 0xffff || g[5] === 0)) {
    return isPublicV4(`${g[6] >> 8}.${g[6] & 255}.${g[7] >> 8}.${g[7] & 255}`);
  }
  if (g[0] === 0x64 && g[1] === 0xff9b) {
    // NAT64 well-known prefix 64:ff9b::/96 — judge the embedded IPv4 too.
    return isPublicV4(`${g[6] >> 8}.${g[6] & 255}.${g[7] >> 8}.${g[7] & 255}`);
  }
  if ((g[0] & 0xfe00) === 0xfc00) return false; // fc00::/7 unique local
  if ((g[0] & 0xffc0) === 0xfe80) return false; // fe80::/10 link-local
  if ((g[0] & 0xff00) === 0xff00) return false; // ff00::/8 multicast
  if (g[0] === 0x2001 && g[1] === 0x0db8) return false; // documentation
  if (g[0] === 0x0100 && g[1] === 0 && g[2] === 0 && g[3] === 0) return false; // discard-only
  return true;
}

export function isPublicAddress(ip: string): boolean {
  const kind = isIP(ip);
  if (kind === 4) return isPublicV4(ip);
  if (kind === 6) return isPublicV6(ip);
  return false;
}

// ── reading the link out of the site's own path ──────────────────────

const OWN_PARAMS = new Set(["format"]);

/**
 * Last labels that are file extensions and never a top-level domain. A path
 * like `/wp-login.php` or `/next.config.ts` is a scanner looking for a file,
 * not a link, so it 404s instead of costing a DNS lookup and a fetch.
 */
const NOT_TLDS = new Set(
  (
    "php phtml asp aspx jsp cgi action inc yml yaml sql bak backup old orig tmp swp env ini conf config cfg " +
    "dist log toml ts tsx js jsx mjs cjs json xml txt htm html css scss map ico png jpg jpeg gif svg webp " +
    "webmanifest gz tgz tar rar xz db sqlite pem crt cer git svn dll exe bat cmd jar war"
  ).split(" "),
);

/**
 * Real top-level domains that are also common file extensions (README.md,
 * backup.zip, install.sh). As a whole path of two labels, `/README.md`,
 * they read as a file; with a path after them, or more labels, they stay
 * links (`/bun.sh/docs`, `/example.com.py/a.pdf`). An explicit `https://`
 * always works.
 */
const FILE_LIKE_TLDS = new Set(["md", "zip", "mov", "sh", "py", "pl", "rs", "do"]);

function bareHostLooksReal(host: string, segments: number): boolean {
  if (!/^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(:\d+)?$/i.test(host)) return false;
  const labels = host.replace(/:\d+$/, "").toLowerCase().split(".");
  const tld = labels[labels.length - 1];
  if (NOT_TLDS.has(tld)) return false;
  if (FILE_LIKE_TLDS.has(tld) && labels.length === 2 && segments === 1) return false;
  return true;
}

/**
 * `/https:/arxiv.org/pdf/1706.03762` (Next collapses the double slash),
 * `/https://…` and a bare `/arxiv.org/…` all mean the same link. A bare
 * host must look like one: dotted, with a top-level domain that is not a
 * file extension. Returns null for paths that are not links at all, so they
 * can 404 normally.
 */
export function linkFromPath(segments: string[], search: Record<string, string | string[] | undefined>): URL | null {
  let parts: string[];
  try {
    parts = segments.map((s) => decodeURIComponent(s)).filter((s) => s !== "");
  } catch {
    return null; // a malformed %-escape is not a link
  }
  if (!parts.length) return null;
  let text: string;
  if (/^https?:$/i.test(parts[0])) {
    if (parts.length < 2) return null;
    text = `${parts[0].toLowerCase()}//${parts.slice(1).join("/")}`;
  } else {
    if (!bareHostLooksReal(parts[0], parts.length)) return null;
    text = `https://${parts.join("/")}`;
  }
  let url: URL;
  try {
    url = new URL(text);
  } catch {
    return null;
  }
  for (const [key, value] of Object.entries(search)) {
    if (OWN_PARAMS.has(key) || value === undefined) continue;
    for (const v of Array.isArray(value) ? value : [value]) url.searchParams.append(key, v);
  }
  return url;
}

// ── the site's own hosts ─────────────────────────────────────────────

/** The project's deployments on shared hosting domains (Vercel and Cloud Run names start with papyrus-). */
const OWN_PLATFORM_HOST = /^papyrus-[a-z0-9-]*\.(?:vercel\.app|(?:[a-z0-9-]+\.)*run\.app)$/i;

function hostOf(value: string | undefined): string | null {
  if (!value?.trim()) return null;
  try {
    return new URL(value.trim()).hostname.toLowerCase();
  } catch {
    return null;
  }
}

/**
 * Hosts the link fetcher never fetches: the site itself, the docs site and
 * the engine (from SITE_URL, NEXT_PUBLIC_DOCS_URL and PAPYRUS_API_URL), plus
 * the default deployments. A subdomain of any of them is refused too.
 */
export function ownHosts(env: Record<string, string | undefined> = process.env): string[] {
  const hosts = [env.SITE_URL, env.NEXT_PUBLIC_DOCS_URL, env.PAPYRUS_API_URL].map(hostOf);
  return [...new Set([...hosts, "papyrus-web.vercel.app", "papyrus-docs.vercel.app"].filter((h): h is string => Boolean(h)))];
}

export function isOwnHost(host: string, hosts: string[]): boolean {
  const name = host.toLowerCase().replace(/\.$/, "");
  return OWN_PLATFORM_HOST.test(name) || hosts.some((own) => name === own || name.endsWith(`.${own}`));
}

// ── document types ───────────────────────────────────────────────────

const TYPES: Record<string, string> = {
  "application/pdf": "pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation": "pptx",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
  "application/epub+zip": "epub",
  "text/csv": "csv",
  "text/tab-separated-values": "tsv",
  "text/html": "html",
  "application/xhtml+xml": "html",
  "text/plain": "txt",
  "text/markdown": "md",
  "application/json": "json",
  "application/x-ipynb+json": "ipynb",
  "message/rfc822": "eml",
  "application/rtf": "rtf",
  "text/rtf": "rtf",
};

const EXTENSIONS = new Set([...Object.values(TYPES), "ipynb", "jsonl"]);

/** The extension to convert as, or null when Papyrus does not take this type. */
export function documentKind(contentType: string, pathname: string): string | null {
  const type = contentType.split(";")[0].trim().toLowerCase();
  if (TYPES[type]) return TYPES[type];
  // Servers often send files as a generic binary or text type: trust the
  // link's own extension then, and let the engine's magic bytes confirm.
  const extension = /\.([a-z0-9]+)$/i.exec(pathname)?.[1]?.toLowerCase();
  if ((type === "application/octet-stream" || type === "binary/octet-stream" || type === "" || type.startsWith("text/")) && extension && EXTENSIONS.has(extension)) {
    return extension;
  }
  return null;
}

// ── the fetch ────────────────────────────────────────────────────────

export type FetchOptions = {
  maxBytes: number;
  /** The whole fetch, every redirect included, must finish within this. */
  timeoutMs?: number;
  maxRedirects?: number;
  /** Hosts never fetched; defaults to ownHosts() from the environment. */
  ownHosts?: string[];
  /**
   * Tests only: treat loopback (127.0.0.1, on any port) as public so a
   * local server can stand in for the internet. Every other non-public
   * address is still refused, so redirects into private space stay tested.
   */
  allowLoopbackForTests?: boolean;
};

export type Fetched = { url: URL; bytes: Uint8Array; contentType: string; filename: string; kind: string };

/** Sent on every fetch; a link route that sees it refuses, so the site never fetches itself through an alias. */
export const USER_AGENT = "PapyrusLinkFetcher/0.1 (+https://github.com/abhichat85/papyrus; converts public documents to Markdown)";

/** True when a request comes from this fetcher (a nested link-trick fetch). */
export function isOwnFetcher(userAgent: string | null | undefined): boolean {
  return (userAgent ?? "").startsWith("PapyrusLinkFetcher/");
}

const isLoopback = (ip: string) => ip === "127.0.0.1" || ip === "::1" || ip === "::ffff:127.0.0.1";

function guardedLookup(allowLoopback: boolean) {
  return (
    hostname: string,
    options: object,
    callback: (error: NodeJS.ErrnoException | null, address: string | LookupAddress[], family?: number) => void,
  ) => {
    dnsLookup(hostname, { all: true }, (error, addresses) => {
      if (error) return callback(error, "", 4);
      const list = addresses as LookupAddress[];
      // Every address must be public; one private answer is enough to refuse.
      const allowed = (ip: string) => isPublicAddress(ip) || (allowLoopback && isLoopback(ip));
      if (list.length === 0 || list.some((a) => !allowed(a.address))) {
        const refused: NodeJS.ErrnoException = new Error("blocked address");
        refused.code = "EBLOCKED";
        return callback(refused, "", 4);
      }
      const wantsAll = (options as { all?: boolean }).all;
      if (wantsAll) return callback(null, list);
      callback(null, list[0].address, list[0].family);
    });
  };
}

function check(url: URL, allowLoopback: boolean, own: string[]) {
  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new LinkError("Only http and https links can be converted.", "bad_link");
  }
  if (url.username || url.password) throw new LinkError("Links with a username or password are not fetched.", "blocked");
  const host = url.hostname.replace(/^\[|\]$/g, "");
  const testLoopback = allowLoopback && isLoopback(host);
  const port = url.port || (url.protocol === "https:" ? "443" : "80");
  if (!testLoopback && port !== "443" && port !== "80") {
    throw new LinkError("Only links on the standard web ports (80 and 443) are fetched.", "blocked");
  }
  if (isIP(host) && !testLoopback && !isPublicAddress(host)) {
    throw new LinkError("That address is not on the public internet.", "blocked");
  }
  if (/^(localhost|.*\.localhost|.*\.local|.*\.internal)$/i.test(host)) {
    throw new LinkError("That address is not on the public internet.", "blocked");
  }
  if (isOwnHost(host, own)) {
    throw new LinkError("Papyrus does not fetch its own pages. Link to the document itself.", "blocked");
  }
}

function filenameFor(url: URL, disposition: string | undefined, kind: string): string {
  const fromHeader = disposition && /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition)?.[1];
  let name: string;
  try {
    name = decodeURIComponent(fromHeader || url.pathname.split("/").filter(Boolean).pop() || url.hostname);
  } catch {
    name = url.hostname;
  }
  name = name.replace(/[^\w.\- ]+/g, "_").slice(0, 120) || "document";
  return new RegExp(`\\.${kind}$`, "i").test(name) ? name : `${name}.${kind}`;
}

const DNS_MISS = new Set(["ENOTFOUND", "ENODATA", "ESERVFAIL", "ENONAME", "EAI_NONAME", "EAI_FAIL", "EAI_AGAIN", "EAI_NODATA"]);

/** A failed connection, in words. A name that does not resolve is "could not be found", however the resolver says it. */
function connectionError(error: NodeJS.ErrnoException & { errors?: NodeJS.ErrnoException[] }): LinkError {
  const first = error.errors?.[0] ?? error;
  if (first.code === "EBLOCKED" || error.code === "EBLOCKED") return new LinkError("That address is not on the public internet.", "blocked");
  if (DNS_MISS.has(first.code ?? "") || first.syscall === "getaddrinfo" || first.syscall?.startsWith("query")) {
    return new LinkError("That site could not be found.", "not_found");
  }
  return new LinkError("The link could not be reached.", "upstream");
}

const timedOut = () => new LinkError("The link took too long to answer.", "timeout");
const tooLarge = (maxBytes: number) => new LinkError(`The file is larger than ${Math.round(maxBytes / 1048576)} MB.`, "too_large");

type Settings = { maxBytes: number; timeoutMs: number; maxRedirects: number; allowLoopback: boolean; own: string[]; deadline: number };

/** One request, resolved as soon as the status and headers arrive; the body is left unread. */
function open(url: URL, settings: Settings, signal: AbortSignal): Promise<http.IncomingMessage> {
  return new Promise((resolve, reject) => {
    const client = url.protocol === "https:" ? https : http;
    const remaining = settings.deadline - Date.now();
    if (remaining <= 0 || signal.aborted) return reject(timedOut());
    const request = client.request(
      url,
      {
        method: "GET",
        headers: { "user-agent": USER_AGENT, accept: "*/*", "accept-encoding": "identity" },
        lookup: guardedLookup(settings.allowLoopback) as never,
        // The idle limit; the overall deadline is the signal.
        timeout: remaining,
        signal,
      },
      resolve,
    );
    request.on("timeout", () => request.destroy(timedOut()));
    request.on("error", (error: NodeJS.ErrnoException) => {
      if (error instanceof LinkError) return reject(error);
      if (signal.aborted || error.name === "AbortError") return reject(timedOut());
      reject(connectionError(error));
    });
    request.end();
  });
}

/** The body, up to maxBytes; stops the moment it is over the cap or the deadline passes. */
function readBody(response: http.IncomingMessage, maxBytes: number, signal: AbortSignal): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    const chunks: Buffer[] = [];
    let total = 0;
    let settled = false;
    const finish = (error: LinkError | null) => {
      if (settled) return;
      settled = true;
      signal.removeEventListener("abort", onAbort);
      if (error) {
        response.destroy();
        reject(error);
      } else {
        resolve(new Uint8Array(Buffer.concat(chunks)));
      }
    };
    const onAbort = () => finish(timedOut());
    if (signal.aborted) return onAbort();
    signal.addEventListener("abort", onAbort);
    response.on("data", (chunk: Buffer) => {
      total += chunk.length;
      if (total > maxBytes) return finish(tooLarge(maxBytes));
      chunks.push(chunk);
    });
    response.on("end", () => finish(null));
    response.on("error", () => finish(signal.aborted ? timedOut() : new LinkError("The link stopped answering part-way.", "upstream")));
    response.on("aborted", () => finish(new LinkError("The link stopped answering part-way.", "upstream")));
  });
}

export async function fetchPublicDocument(start: URL, options: FetchOptions): Promise<Fetched> {
  const timeoutMs = options.timeoutMs ?? LINK_TIMEOUT_SECONDS * 1000;
  const settings: Settings = {
    maxBytes: options.maxBytes,
    timeoutMs,
    maxRedirects: options.maxRedirects ?? LINK_MAX_REDIRECTS,
    allowLoopback: Boolean(options.allowLoopbackForTests),
    own: options.ownHosts ?? ownHosts(),
    deadline: Date.now() + timeoutMs,
  };
  // One deadline for the whole fetch: every hop and the body share it.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    let url = start;
    for (let hop = 0; ; hop += 1) {
      check(url, settings.allowLoopback, settings.own);
      const response = await open(url, settings, controller.signal);
      const status = response.statusCode ?? 0;
      const headers = response.headers;
      if (status >= 300 && status < 400) {
        response.destroy();
        if (hop >= settings.maxRedirects) throw new LinkError("The link redirects too many times.", "too_many_redirects");
        const location = headers.location;
        if (!location) throw new LinkError("The link redirects nowhere.", "upstream");
        url = new URL(location, url);
        continue;
      }
      // Everything below is decided from the headers; a refused body is never read.
      if (status < 200 || status >= 300) {
        response.destroy();
        if (status === 401) throw new LinkError("That link needs a sign-in, so it cannot be fetched.", "upstream");
        if (status === 403) {
          throw new LinkError("That site refused the request (403). It may need a sign-in or block automated downloads.", "upstream");
        }
        if (status === 404 || status === 410) throw new LinkError(`Nothing was found at that link (${status}).`, "not_found");
        throw new LinkError(`The site answered with an error (${status}).`, "upstream");
      }
      const contentType = String(headers["content-type"] ?? "");
      const disposition = headers["content-disposition"] as string | undefined;
      const declaredName = disposition && /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition)?.[1];
      // Download links often name the file only in Content-Disposition.
      const kind = documentKind(contentType, url.pathname) ?? (declaredName ? documentKind(contentType, `/${declaredName}`) : null);
      if (!kind) {
        response.destroy();
        const shown = contentType.split(";")[0] || "an unknown type";
        throw new LinkError(`That link is ${shown}, which Papyrus does not convert.`, "unsupported");
      }
      if (Number(headers["content-length"] ?? 0) > settings.maxBytes) {
        response.destroy();
        throw tooLarge(settings.maxBytes);
      }
      const bytes = await readBody(response, settings.maxBytes, controller.signal);
      if (bytes.length === 0) throw new LinkError("The link returned an empty file.", "upstream");
      return { url, bytes, contentType, kind, filename: filenameFor(url, disposition, kind) };
    }
  } finally {
    clearTimeout(timer);
  }
}
