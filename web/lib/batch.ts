/**
 * The converter's batch queue. Pure logic — no React, no DOM — so the rules
 * (one file at a time, wait out rate limits, a failure stays with its file)
 * can be tested without a browser.
 */

import { HOSTED_FILE_BYTES } from "./limits";

export type Chunk = {
  id: string;
  index: number;
  text: string;
  heading_path: string[];
  pages: number[];
  token_estimate: number;
};

/** The JSON the /api/convert proxy returns on success. */
export type ConvertResult = {
  markdown: string;
  title: string | null;
  format: string;
  detected_via: string;
  filename: string;
  sha256: string;
  word_count: number;
  block_count: number;
  warnings: string[];
  duration_ms: number;
  chunks: Chunk[];
  ir: object;
  manifest: object;
  baseline?: string;
  headline?: string;
  recovered?: Record<string, number>;
  /** `/s/<token>`, signed by the server for this conversion; null when it cannot sign. */
  share?: string | null;
};

export type ItemStatus = "waiting" | "converting" | "rate_limited" | "done" | "failed";

export type BatchItem = {
  id: string;
  name: string;
  size: number;
  status: ItemStatus;
  waitSeconds?: number;
  /** True once a conversion has run past SLOW_AFTER_MS: the engine is most likely starting up. */
  slow?: boolean;
  result?: ConvertResult;
  error?: string;
  /** The engine's error code, or "network"; for analytics only. */
  code?: string;
  requestId?: string;
  warnings: string[];
};

export const MAX_BATCH = 20;
export const CAP_MESSAGE = "Up to 20 files at a time.";
export const NETWORK_MESSAGE = "Network error — check your connection and try again.";
export const WARMING_MESSAGE = "Starting the converter — the first file after a quiet spell can take up to a minute.";
/** A conversion that has not come back after this long gets the warming message. */
export const SLOW_AFTER_MS = 8_000;
/** What the engine answers while it is cold or restarting; the file is tried once more. */
const COLD_STATUSES = new Set([502, 503, 504]);
const DEFAULT_RETRY_SECONDS = 5;
const MAX_RETRY_SECONDS = 60;

let counter = 0;
function newId(): string {
  counter += 1;
  return `f${Date.now().toString(36)}-${counter}`;
}

/**
 * The ceiling to assume when /api/formats cannot be reached: the hosted
 * site's hosted file limit (HOSTED_FILE_BYTES), which is also under Vercel's request-body cap, so an oversized
 * file still gets our message instead of a bare 413.
 */
export const FALLBACK_UPLOAD_LIMIT_BYTES = HOSTED_FILE_BYTES;

/** The ceiling the server reported, or the fallback when it did not send a usable number. */
export function uploadLimitFrom(body: unknown): number {
  const value = (body as { upload_limit_bytes?: unknown } | null)?.upload_limit_bytes;
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : FALLBACK_UPLOAD_LIMIT_BYTES;
}

function limitLabel(maxBytes: number): string {
  return maxBytes >= 1024 * 1024 ? `${Math.round(maxBytes / (1024 * 1024))} MB` : `${Math.round(maxBytes / 1024)} KB`;
}

export function addFiles(
  items: BatchItem[],
  files: { name: string; size: number }[],
  maxBytes: number,
): { items: BatchItem[]; refused: string[] } {
  const next = [...items];
  const refused: string[] = [];
  for (const file of files) {
    if (next.length >= MAX_BATCH) {
      refused.push(file.name);
      continue;
    }
    const tooBig = file.size > maxBytes;
    next.push({
      id: newId(),
      name: file.name,
      size: file.size,
      status: tooBig ? "failed" : "waiting",
      warnings: [],
      ...(tooBig
        ? {
            error: `This demo accepts files up to ${limitLabel(maxBytes)}. Papyrus itself handles 50 MB — run it locally for anything larger.`,
          }
        : {}),
    });
  }
  return { items: next, refused };
}

/** Seconds to wait after a 429: 5 when the header is missing or unusable, at least 1, never more than 60. */
export function retryDelay(header: string | null): number {
  if (header === null || header.trim() === "") return DEFAULT_RETRY_SECONDS;
  const seconds = Number(header);
  if (!Number.isFinite(seconds) || seconds < 0) return DEFAULT_RETRY_SECONDS;
  return Math.min(Math.max(Math.ceil(seconds), 1), MAX_RETRY_SECONDS);
}

type Deps = {
  convert(id: string): Promise<Response>;
  sleep(ms: number): Promise<void>;
  onChange(items: BatchItem[]): void;
  signal?: AbortSignal;
  /** How long before a conversion is called slow; SLOW_AFTER_MS unless a test says otherwise. */
  slowAfterMs?: number;
};

async function readBody(response: Response): Promise<Record<string, unknown> | null> {
  try {
    const body = await response.json();
    return body && typeof body === "object" ? (body as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

/**
 * Convert every waiting item, strictly one at a time and in order. The array
 * is read live, so files appended while it runs are picked up; items are
 * replaced in place and the same array is returned.
 */
export async function runQueue(items: BatchItem[], deps: Deps): Promise<BatchItem[]> {
  const update = (id: string, patch: Partial<BatchItem>, drop: (keyof BatchItem)[] = []) => {
    const index = items.findIndex((i) => i.id === id);
    if (index === -1) return;
    const next = { ...items[index], ...patch };
    for (const key of drop) delete next[key];
    items[index] = next;
    deps.onChange([...items]);
  };
  const aborted = () => deps.signal?.aborted === true;

  for (;;) {
    if (aborted()) break;
    const current = items.find((i) => i.status === "waiting");
    if (!current) break;
    const id = current.id;
    update(id, { status: "converting" }, ["error", "code", "requestId", "slow"]);
    let retried = false;

    for (;;) {
      let response: Response;
      const slowTimer = setTimeout(() => {
        if (items.find((i) => i.id === id)?.status === "converting") update(id, { slow: true });
      }, deps.slowAfterMs ?? SLOW_AFTER_MS);
      try {
        response = await deps.convert(id);
      } catch {
        clearTimeout(slowTimer);
        update(id, { status: "failed", error: NETWORK_MESSAGE, code: "network" }, ["waitSeconds", "slow"]);
        break;
      }
      clearTimeout(slowTimer);

      // A cold engine answers 502, 503 or 504 (or the proxy's own 504 when it
      // gave up waiting). The next try usually finds it up; only one is made.
      if (COLD_STATUSES.has(response.status) && !retried && !aborted()) {
        retried = true;
        update(id, { slow: true });
        continue;
      }

      if (response.status === 429) {
        const seconds = retryDelay(response.headers.get("retry-after"));
        update(id, { status: "rate_limited", waitSeconds: seconds });
        await deps.sleep(seconds * 1000);
        if (aborted()) {
          update(id, { status: "waiting" }, ["waitSeconds"]);
          break;
        }
        update(id, { status: "converting" }, ["waitSeconds"]);
        continue;
      }

      const body = await readBody(response);
      if (!response.ok || !body || (response.ok && typeof body.markdown !== "string")) {
        const message = typeof body?.error === "string" && body.error ? body.error : "Conversion failed.";
        const requestId = typeof body?.request_id === "string" ? body.request_id : response.headers.get("x-request-id") ?? undefined;
        const code = typeof body?.code === "string" && body.code ? body.code : "error";
        update(id, { status: "failed", error: message, code, ...(requestId ? { requestId } : {}) }, ["waitSeconds", "slow"]);
        break;
      }
      const warnings = Array.isArray(body.warnings) ? body.warnings.filter((w): w is string => typeof w === "string") : [];
      update(id, { status: "done", result: body as unknown as ConvertResult, warnings }, ["waitSeconds", "error", "code", "slow"]);
      break;
    }
  }
  return items;
}

/**
 * What a file's row says. A success with warnings never reads as a clean
 * "Done": the count is part of the label, so a time-budget stop is visible
 * at a glance. A failure shows the error text /api/convert returned (a parse
 * error's library detail already made a plain sentence: lib/engine-errors.ts).
 */
export function statusLabel(item: BatchItem): string {
  switch (item.status) {
    case "waiting":
      return "Waiting";
    case "converting":
      return item.slow ? WARMING_MESSAGE : "Converting…";
    case "rate_limited":
      return `Waiting ${item.waitSeconds ?? DEFAULT_RETRY_SECONDS} s`;
    case "done": {
      const count = item.warnings.length;
      return count === 0 ? "Done" : `Done, with ${count} warning${count === 1 ? "" : "s"}`;
    }
    case "failed":
      return item.error || "Conversion failed.";
  }
}

/**
 * What to call each file in the list. Two files with the same name are told
 * apart by their place: the second "report.pdf" is "report.pdf (2)", the
 * way "Download all" names its second report.md. A name used once is left as
 * it is.
 */
export function displayNames(items: BatchItem[]): Map<string, string> {
  const count = new Map<string, number>();
  const names = new Map<string, string>();
  for (const item of items) {
    const n = (count.get(item.name) ?? 0) + 1;
    count.set(item.name, n);
    names.set(item.id, n === 1 ? item.name : `${item.name} (${n})`);
  }
  return names;
}

/**
 * The lines a screen reader should hear for this update: one per file whose
 * label changed since the last call, "name: label", or "name failed: error"
 * so an engine message never reads as anything but a failure. `seen`
 * remembers what was last said for each file, so a re-render repeats nothing.
 * A file that is only waiting its turn is not announced.
 */
export function announcements(seen: Map<string, string>, items: BatchItem[]): string[] {
  const lines: string[] = [];
  const names = displayNames(items);
  for (const item of items) {
    const label = statusLabel(item);
    if (seen.get(item.id) === label) continue;
    const quiet = item.status === "waiting" && !seen.has(item.id);
    seen.set(item.id, label);
    const name = names.get(item.id) ?? item.name;
    if (!quiet) lines.push(item.status === "failed" ? `${name} failed: ${label}` : `${name}: ${label}`);
  }
  return lines;
}

/**
 * The line said once a run of two or more files ends, so the last thing a
 * screen reader hears is the outcome of the whole batch rather than of its
 * last file: "Batch finished: 17 converted, 3 failed." A run that ends with
 * files still waiting was stopped, and says so.
 */
export function batchSummary(items: BatchItem[]): string | null {
  if (items.length < 2) return null;
  const converted = items.filter((item) => item.status === "done").length;
  const failed = items.filter((item) => item.status === "failed").length;
  const left = items.length - converted - failed;
  const parts = [`${converted} converted`];
  if (failed) parts.push(`${failed} failed`);
  if (left) parts.push(`${left} not converted yet`);
  return `Batch ${left ? "stopped" : "finished"}: ${parts.join(", ")}.`;
}

/** A sleep for `runQueue` that ends as soon as `signal` fires, so Stop never waits out a rate limit. */
export function abortableSleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    if (signal?.aborted) {
      resolve();
      return;
    }
    const finish = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", finish);
      resolve();
    };
    const timer = setTimeout(finish, ms);
    signal?.addEventListener("abort", finish, { once: true });
  });
}

/**
 * Which file to show after adding some. A fresh batch (or files added once the
 * last one finished) shows the first new file; files added while a batch runs
 * leave the visitor's choice alone. `wasRunning` must be read before the add
 * restarts the queue.
 */
export function selectionAfterAdd(current: string | null, firstAdded: string, wasRunning: boolean): string {
  return wasRunning && current ? current : firstAdded;
}
