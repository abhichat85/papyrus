import { afterEach, describe, expect, it, vi } from "vitest";

// No Next.js cache under vitest: run the conversion directly.
vi.mock("next/cache", () => ({ unstable_cache: (fn: () => unknown) => fn }));
vi.mock("./link-fetch", async (original) => ({
  ...(await original<typeof import("./link-fetch")>()),
  fetchPublicDocument: vi.fn(async (url: URL) => ({
    url,
    bytes: new Uint8Array([37, 80, 68, 70]),
    contentType: "application/pdf",
    filename: "a.pdf",
    kind: "pdf",
  })),
}));

const { ENGINE_DEADLINE_MS, convertLink, retryAfterSeconds } = await import("./convert-link");

afterEach(() => {
  vi.unstubAllGlobals();
});

const engine = (status: number, body: object, headers: Record<string, string> = {}) =>
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(body), { status, headers })));

describe("convertLink", () => {
  it("passes the engine's rate limit on as rate_limited, with its wait", async () => {
    engine(429, { error: "slow down", code: "rate_limited" }, { "retry-after": "17" });
    expect(await convertLink("https://example.com/a.pdf", "1.2.3.4")).toEqual({
      ok: false,
      code: "rate_limited",
      message: "Too many conversions from here — try again in a minute.",
      retryAfter: 17,
    });
  });

  it("shows a plain sentence for a parse error, not the library's text", async () => {
    engine(422, { error: "Could not open PDF: Failed to open stream", code: "parse_error" });
    const outcome = await convertLink("https://example.com/b.pdf", null);
    expect(!outcome.ok && outcome.message).toBe("This PDF could not be opened. It may be damaged or password-protected.");
  });

  it.each([502, 503, 504])("treats an engine %i as the converter starting, with a 30 s wait", async (status) => {
    engine(status, {});
    expect(await convertLink("https://example.com/a.pdf", null)).toEqual({
      ok: false,
      code: "starting",
      message: "The converter is starting up — try again in a moment.",
      retryAfter: 30,
    });
  });

  it("treats an engine that does not answer in time as starting", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => Promise.reject(new DOMException("timed out", "TimeoutError"))));
    const outcome = await convertLink("https://example.com/a.pdf", null);
    expect(!outcome.ok && outcome.code).toBe("starting");
  });

  it("gives the engine call a deadline under the route's 60 s", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ markdown: "# A" }), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);
    await convertLink("https://example.com/c.pdf", null);
    const init = (fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1];
    expect(init.signal).toBeInstanceOf(AbortSignal);
    expect(ENGINE_DEADLINE_MS).toBeLessThan(60_000);
  });

  it("returns the Markdown on success", async () => {
    engine(200, { markdown: "# A", format: "pdf", word_count: 1 });
    const outcome = await convertLink("https://example.com/a.pdf", null);
    expect(outcome.ok && outcome.result.markdown).toBe("# A");
  });
});

describe("retryAfterSeconds", () => {
  it("reads seconds, and falls back to a minute", () => {
    expect(retryAfterSeconds("12")).toBe(12);
    expect(retryAfterSeconds("0.2")).toBe(1);
    expect(retryAfterSeconds(null)).toBe(60);
    expect(retryAfterSeconds("Wed, 21 Oct 2026 07:28:00 GMT")).toBe(60);
    expect(retryAfterSeconds("99999")).toBe(600);
  });
});
