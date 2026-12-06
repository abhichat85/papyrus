import { describe, expect, it } from "vitest";
import { contentSecurityPolicy } from "./security-headers";

async function rootHeaders() {
  const config = (await import("../next.config")).default;
  const rules = await config.headers!();
  return rules.find((rule) => rule.source === "/:path*")?.headers ?? [];
}

describe("security headers", () => {
  it("sends the whole set on every path", async () => {
    const headers = await rootHeaders();
    expect(headers).toEqual([
      { key: "Referrer-Policy", value: "strict-origin" },
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Content-Security-Policy", value: contentSecurityPolicy(false) },
    ]);
  });

  it("does not announce Next.js", async () => {
    const config = (await import("../next.config")).default;
    expect(config.poweredByHeader).toBe(false);
  });

  it("is the policy the site was audited against", () => {
    expect(contentSecurityPolicy()).toBe(
      "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
        "img-src 'self' data: blob: https:; font-src 'self' data:; connect-src 'self'; frame-src 'none'; " +
        "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self' https://github.com",
    );
  });

  it("forbids framing, plugins and foreign scripts, and allows eval only in development", () => {
    const policy = contentSecurityPolicy();
    expect(policy).toContain("frame-ancestors 'none'");
    expect(policy).toContain("object-src 'none'");
    expect(policy).not.toMatch(/script-src[^;]*(https?:|\*|'unsafe-eval')/);
    expect(policy).not.toMatch(/connect-src[^;]*(https?:|\*)/);
    expect(contentSecurityPolicy(true)).toContain("'unsafe-eval'");
  });
});
