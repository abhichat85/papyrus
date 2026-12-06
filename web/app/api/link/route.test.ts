import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { LinkOutcome } from "@/lib/server/convert-link";

const convertLink = vi.fn<(link: string, client: string | null) => Promise<LinkOutcome>>();
vi.mock("@/lib/server/convert-link", () => ({ convertLink }));

const { GET } = await import("./[...link]/route");
const { USER_AGENT } = await import("@/lib/server/link-fetch");
const { FAILED_LINKS_PER_MINUTE } = await import("@/lib/server/link-limits");

let n = 0;
/** Each test is its own visitor, so the shared limiter does not carry over. */
const call = (segments: string[], headers: Record<string, string> = {}) =>
  GET(new NextRequest(`https://site.test/api/link/${segments.join("/")}`, { headers: { "x-forwarded-for": `198.51.100.${++n}`, ...headers } }), {
    params: Promise.resolve({ link: segments }),
  });

beforeEach(() => convertLink.mockReset());

describe("GET /api/link (the ?format=md link trick)", () => {
  it("answers 429 with Retry-After when the engine is rate limiting", async () => {
    convertLink.mockResolvedValue({ ok: false, code: "rate_limited", message: "Too many conversions", retryAfter: 30 });
    const response = await call(["https:", "example.com", "a.pdf"]);
    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("30");
  });

  it("answers 503 with Retry-After: 30 while the engine is starting, and does not count it against the visitor", async () => {
    convertLink.mockResolvedValue({ ok: false, code: "starting", message: "The converter is starting up — try again in a moment.", retryAfter: 30 });
    const visitor = { "x-forwarded-for": "203.0.113.88" };
    for (let i = 0; i < FAILED_LINKS_PER_MINUTE + 2; i += 1) {
      const response = await call(["https:", "example.com", "a.pdf"], visitor);
      expect(response.status).toBe(503);
      expect(response.headers.get("retry-after")).toBe("30");
    }
  });

  it("answers 404 when nothing is at the link, or the site does not exist", async () => {
    convertLink.mockResolvedValue({ ok: false, code: "not_found", message: "That site could not be found." });
    const response = await call(["https:", "no-such-host.invalid", "a.pdf"]);
    expect(response.status).toBe(404);
    expect(await response.text()).toBe("That site could not be found.\n");
  });

  it("answers 400 for a scanner path, without fetching anything", async () => {
    const response = await call(["wp-login.php"]);
    expect(response.status).toBe(400);
    expect(convertLink).not.toHaveBeenCalled();
  });

  it("refuses a request from its own fetcher", async () => {
    const response = await call(["https:", "example.com", "a.pdf"], { "user-agent": USER_AGENT });
    expect(response.status).toBe(403);
    expect(convertLink).not.toHaveBeenCalled();
  });

  it("holds a visitor whose links keep failing, without fetching again", async () => {
    convertLink.mockResolvedValue({ ok: false, code: "blocked", message: "That address is not on the public internet." });
    const visitor = { "x-forwarded-for": "203.0.113.77" };
    for (let i = 0; i < FAILED_LINKS_PER_MINUTE; i += 1) {
      expect((await call(["https:", "example.com", `${i}.pdf`], visitor)).status).toBe(403);
    }
    const held = await call(["https:", "example.com", "next.pdf"], visitor);
    expect(held.status).toBe(429);
    expect(Number(held.headers.get("retry-after"))).toBeGreaterThan(0);
    expect(convertLink).toHaveBeenCalledTimes(FAILED_LINKS_PER_MINUTE);
  });

  it("serves the Markdown on success", async () => {
    convertLink.mockResolvedValue({
      ok: true,
      result: {
        link: "https://example.com/a.pdf",
        finalUrl: "https://example.com/a.pdf",
        filename: "a.pdf",
        format: "pdf",
        title: null,
        markdown: "# A\n",
        wordCount: 1,
        headline: null,
        baseline: null,
        recovered: {},
        convertedAt: "2026-12-07T00:00:00Z",
      },
    });
    const response = await call(["https:", "example.com", "a.pdf"]);
    expect(response.status).toBe(200);
    expect(await response.text()).toBe("# A\n");
  });
});
