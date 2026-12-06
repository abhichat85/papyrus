/**
 * What the link routes answer when a link fails, and how often one visitor
 * may make them fail.
 *
 * A successful conversion is cached and counted by the engine's per-visitor
 * rate limit. A failed fetch never reaches the engine, so without a limit
 * here anyone could use the site to make unlimited outbound requests. This
 * limiter counts failed links per visitor in this server's memory: on a
 * platform that runs several instances, each counts on its own, so the
 * effective limit is a multiple of FAILED_LINKS_PER_MINUTE. Nothing is
 * written anywhere, and an entry is gone a minute after the last failure.
 */

/** The HTTP status for each failure code; anything else is a bad gateway. */
const STATUS: Record<string, number> = {
  bad_link: 400,
  blocked: 403,
  not_found: 404,
  too_large: 413,
  unsupported: 415,
  rate_limited: 429,
  starting: 503,
  timeout: 504,
  too_many_redirects: 508,
};

export function linkStatus(code: string): number {
  return STATUS[code] ?? 502;
}

export const FAILED_LINKS_PER_MINUTE = 10;
const WINDOW_MS = 60_000;
/** Past this many visitors in memory, expired entries are swept; past it again, all are. */
const MAX_KEYS = 5000;

export class FailureLimiter {
  private hits = new Map<string, number[]>();

  constructor(
    private readonly limit = FAILED_LINKS_PER_MINUTE,
    private readonly windowMs = WINDOW_MS,
    private readonly now: () => number = Date.now,
  ) {}

  private recent(key: string): number[] {
    const cutoff = this.now() - this.windowMs;
    const list = (this.hits.get(key) ?? []).filter((at) => at > cutoff);
    if (list.length) this.hits.set(key, list);
    else this.hits.delete(key);
    return list;
  }

  /** Seconds until this visitor may try another link, or 0 when they may now. */
  wait(key: string): number {
    const list = this.recent(key);
    if (list.length < this.limit) return 0;
    return Math.max(1, Math.ceil((list[0] + this.windowMs - this.now()) / 1000));
  }

  /** Count one failed link for this visitor. */
  record(key: string): void {
    const list = this.recent(key);
    list.push(this.now());
    this.hits.set(key, list);
    if (this.hits.size > MAX_KEYS) {
      for (const other of [...this.hits.keys()]) this.recent(other);
      if (this.hits.size > MAX_KEYS) this.hits.clear();
    }
  }
}

/** The one limiter both link routes share (per server instance). */
export const failedLinks = new FailureLimiter();

/**
 * Failures that count against the visitor: every one except the engine's
 * own rate limit, which it counts itself, and a cold engine, which is not
 * the visitor's doing.
 */
export function countsAsFailure(code: string): boolean {
  return code !== "rate_limited" && code !== "starting";
}

export const TOO_MANY_FAILURES = "Too many links from here could not be fetched. Try again in a minute.";

/** The visitor's address as the platform reports it, for the limiter key; "unknown" when there is none. */
export function visitorKey(forwardedFor: string | null, realIp: string | null): string {
  return forwardedFor?.split(",")[0]?.trim() || realIp?.trim() || "unknown";
}
