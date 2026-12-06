import { describe, expect, it } from "vitest";
import { SITE_NAME, openGraphFor } from "@/lib/og";
import { SECURITY_HEADERS } from "@/lib/security-headers";
import { WEB_URL } from "@/lib/site";

describe("Open Graph", () => {
  it("names the page and the site, and carries an image", () => {
    const og = openGraphFor({ title: "Errors · Papyrus docs", description: "Every code.", url: "/errors" });
    expect(og).toMatchObject({ title: "Errors · Papyrus docs", description: "Every code.", url: "/errors", siteName: SITE_NAME });
    expect(og.images).toEqual([expect.objectContaining({ url: `${WEB_URL}/opengraph-image`, width: 1200, height: 630 })]);
  });
});

describe("security headers", () => {
  it("are the web site's baseline", () => {
    expect(SECURITY_HEADERS).toEqual([
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "strict-origin" },
      { key: "X-Frame-Options", value: "DENY" },
    ]);
  });
});
