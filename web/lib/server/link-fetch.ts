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
 * - a size cap enforced while streaming, a time limit for the whole fetch,
 *   no cookies or credentials, and an honest User-Agent;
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
      | "too_many_redirects",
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
 * `/https:/arxiv.org/pdf/1706.03762` (Next collapses the double slash),
 * `/https://…` and a bare `/arxiv.org/…` all mean the same link. Returns
 * null for paths that are not links at all, so they can 404 normally.
 */
export function linkFromPath(segments: string[], search: Record<string, string | string[] | undefined>): URL | null {
  const parts = segments.map((s) => decodeURIComponent(s)).filter((s) => s !== "");
  if (!parts.length) return null;
  let text: string;
  if (/^https?:$/i.test(parts[0])) {
    if (parts.length < 2) return null;
    text = `${parts[0].toLowerCase()}//${parts.slice(1).join("/")}`;
  } else {
    // A bare host must look like one: a dot, a letter-only TLD, and not a
    // file the site itself serves (favicon.ico, robots.txt…).
    if (!/^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}(:\d+)?$/i.test(parts[0])) return null;
    if (parts.length === 1 && /\.(ico|png|svg|txt|xml|js|css|map|json|webmanifest)$/i.test(parts[0])) return null;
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
  timeoutMs?: number;
  maxRedirects?: number;
  /**
   * Tests only: treat loopback (127.0.0.1, on any port) as public so a
   * local server can stand in for the internet. Every other non-public
   * address is still refused, so redirects into private space stay tested.
   */
  allowLoopbackForTests?: boolean;
};

export type Fetched = { url: URL; bytes: Uint8Array; contentType: string; filename: string; kind: string };

const USER_AGENT = "PapyrusLinkFetcher/0.1 (+https://github.com/abhichat85/papyrus; converts public documents to Markdown)";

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

function check(url: URL, allowLoopback: boolean) {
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
}

function filenameFor(url: URL, disposition: string | undefined, kind: string): string {
  const fromHeader = disposition && /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition)?.[1];
  let name = decodeURIComponent(fromHeader || url.pathname.split("/").filter(Boolean).pop() || url.hostname);
  name = name.replace(/[^\w.\- ]+/g, "_").slice(0, 120) || "document";
  return new RegExp(`\\.${kind}$`, "i").test(name) ? name : `${name}.${kind}`;
}

function getOnce(
  url: URL,
  options: Required<Omit<FetchOptions, "allowLoopbackForTests">> & { allowLoopback: boolean; deadline: number },
): Promise<{ status: number; headers: http.IncomingHttpHeaders; bytes?: Uint8Array }> {
  return new Promise((resolve, reject) => {
    const client = url.protocol === "https:" ? https : http;
    const remaining = options.deadline - Date.now();
    if (remaining <= 0) return reject(new LinkError("The link took too long to answer.", "timeout"));
    const request = client.request(
      url,
      {
        method: "GET",
        headers: { "user-agent": USER_AGENT, accept: "*/*", "accept-encoding": "identity" },
        lookup: guardedLookup(options.allowLoopback) as never,
        timeout: remaining,
      },
      (response) => {
        const status = response.statusCode ?? 0;
        if (status >= 300 && status < 400) {
          response.resume();
          return resolve({ status, headers: response.headers });
        }
        const declared = Number(response.headers["content-length"] ?? 0);
        if (declared > options.maxBytes) {
          response.destroy();
          return reject(new LinkError(`The file is larger than ${Math.round(options.maxBytes / 1048576)} MB.`, "too_large"));
        }
        const chunks: Buffer[] = [];
        let total = 0;
        response.on("data", (chunk: Buffer) => {
          total += chunk.length;
          if (total > options.maxBytes) {
            response.destroy();
            reject(new LinkError(`The file is larger than ${Math.round(options.maxBytes / 1048576)} MB.`, "too_large"));
            return;
          }
          chunks.push(chunk);
        });
        response.on("end", () => resolve({ status, headers: response.headers, bytes: new Uint8Array(Buffer.concat(chunks)) }));
        response.on("error", () => reject(new LinkError("The link stopped answering part-way.", "upstream")));
      },
    );
    request.on("timeout", () => request.destroy(new LinkError("The link took too long to answer.", "timeout")));
    request.on("error", (error: NodeJS.ErrnoException) => {
      if (error instanceof LinkError) return reject(error);
      if (error.code === "EBLOCKED") return reject(new LinkError("That address is not on the public internet.", "blocked"));
      if (error.code === "ENOTFOUND" || error.code === "EAI_AGAIN") return reject(new LinkError("That site could not be found.", "upstream"));
      reject(new LinkError("The link could not be reached.", "upstream"));
    });
    request.end();
  });
}

export async function fetchPublicDocument(start: URL, options: FetchOptions): Promise<Fetched> {
  const settings = {
    maxBytes: options.maxBytes,
    timeoutMs: options.timeoutMs ?? LINK_TIMEOUT_SECONDS * 1000,
    maxRedirects: options.maxRedirects ?? LINK_MAX_REDIRECTS,
    allowLoopback: Boolean(options.allowLoopbackForTests),
    deadline: Date.now() + (options.timeoutMs ?? LINK_TIMEOUT_SECONDS * 1000),
  };
  let url = start;
  for (let hop = 0; ; hop += 1) {
    check(url, settings.allowLoopback);
    const { status, headers, bytes } = await getOnce(url, settings);
    if (status >= 300 && status < 400) {
      if (hop >= settings.maxRedirects) throw new LinkError("The link redirects too many times.", "too_many_redirects");
      const location = headers.location;
      if (!location) throw new LinkError("The link redirects nowhere.", "upstream");
      url = new URL(location, url);
      continue;
    }
    if (status === 401) throw new LinkError("That link needs a sign-in, so it cannot be fetched.", "upstream");
    if (status === 403) {
      throw new LinkError("That site refused the request (403). It may need a sign-in or block automated downloads.", "upstream");
    }
    if (status === 404) throw new LinkError("Nothing was found at that link (404).", "upstream");
    if (status < 200 || status >= 300) throw new LinkError(`The site answered with an error (${status}).`, "upstream");
    const contentType = String(headers["content-type"] ?? "");
    const disposition = headers["content-disposition"] as string | undefined;
    const declaredName = disposition && /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition)?.[1];
    // Download links often name the file only in Content-Disposition.
    const kind = documentKind(contentType, url.pathname) ?? (declaredName ? documentKind(contentType, `/${declaredName}`) : null);
    if (!kind) {
      const shown = contentType.split(";")[0] || "an unknown type";
      throw new LinkError(`That link is ${shown}, which Papyrus does not convert.`, "unsupported");
    }
    if (!bytes || bytes.length === 0) throw new LinkError("The link returned an empty file.", "upstream");
    return { url, bytes, contentType, kind, filename: filenameFor(url, disposition, kind) };
  }
}
