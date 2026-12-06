import { describe, expect, it } from "vitest";
import { FailureLimiter, countsAsFailure, linkStatus, visitorKey } from "./link-limits";

describe("linkStatus", () => {
  it.each([
    ["not_found", 404],
    ["rate_limited", 429],
    ["starting", 503],
    ["bad_link", 400],
    ["blocked", 403],
    ["too_large", 413],
    ["unsupported", 415],
    ["timeout", 504],
    ["too_many_redirects", 508],
    ["upstream", 502],
    ["error", 502],
  ])("%s answers %i", (code, status) => {
    expect(linkStatus(code)).toBe(status);
  });
});

describe("FailureLimiter", () => {
  it("holds a visitor after the limit, for the rest of the minute, and lets them go after", () => {
    let now = 1_000_000;
    const limiter = new FailureLimiter(3, 60_000, () => now);
    for (let i = 0; i < 3; i += 1) {
      expect(limiter.wait("a")).toBe(0);
      limiter.record("a");
      now += 1000;
    }
    expect(limiter.wait("a")).toBe(57);
    expect(limiter.wait("b")).toBe(0); // another visitor is untouched
    now += 57_000;
    expect(limiter.wait("a")).toBe(0);
  });

  it("only failures count, not the engine's own rate limit", () => {
    expect(countsAsFailure("blocked")).toBe(true);
    expect(countsAsFailure("not_found")).toBe(true);
    expect(countsAsFailure("rate_limited")).toBe(false);
    expect(countsAsFailure("starting")).toBe(false);
  });
});

describe("visitorKey", () => {
  it("takes the first forwarded address, then the real IP, then unknown", () => {
    expect(visitorKey("1.2.3.4, 10.0.0.1", "5.6.7.8")).toBe("1.2.3.4");
    expect(visitorKey(null, "5.6.7.8")).toBe("5.6.7.8");
    expect(visitorKey(null, null)).toBe("unknown");
  });
});
