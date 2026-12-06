import { describe, expect, it } from "vitest";
import { createHmac } from "node:crypto";
import { gzipSync } from "node:zlib";
import { buildPayload, MAX_TOKEN_LENGTH, parseSharePayload, type SharePayload } from "./share";
import { MAX_SIGNED_TOKEN_LENGTH, decodeToken, encodeToken, shareSecret } from "./server/share-token";

const SECRET = "test-secret";
const encode = (p: SharePayload) => encodeToken(p, SECRET);
const decode = (t: string) => decodeToken(t, SECRET);
/** The payload half of a token: what the link budget was set for. */
const body = (t: string) => t.slice(0, t.lastIndexOf("."));

const MARKDOWN = `---
title: Quarterly Review
source:
  sha256: abc123
---

# Quarterly Review

Opening paragraph that survives naive extraction perfectly well.

## The numbers

| Metric | FY 2024 | FY 2025 |
| --- | ---: | ---: |
| Revenue | 10,040,000 | 14,120,000 |
| EBITDA | 905,000 | 2,140,000 |

## Decisions needed

Something after the table.
`;

const BASELINE = `Quarterly Review
Opening paragraph that survives naive extraction perfectly well.
The numbers
Decisions needed
Something after the table.`;

function build(overrides: Partial<Parameters<typeof buildPayload>[0]> = {}) {
  return buildPayload({
    filename: "quarterly-review.docx",
    format: "docx",
    title: "Quarterly Review",
    headline: "Recovered 1 table (24 cells), 4 headings.",
    baseline: BASELINE,
    markdown: MARKDOWN,
    recovered: { headings: 4, tables: 1, table_cells: 24, list_items: 9, pages: 0, running_headers_removed: 0 },
    ...overrides,
  });
}

describe("buildPayload", () => {
  it("drops the frontmatter without truncating at a table separator", () => {
    // `markdown.split("---")` also splits on `| --- | ---: |`, so a naive
    // slice loses the entire table.
    const payload = build();
    expect(payload.a.join("\n")).toContain("| Revenue | 10,040,000 | 14,120,000 |");
    expect(payload.a.join("\n")).not.toContain("sha256");
  });

  it("centres the excerpt on the recovered table, not the opening prose", () => {
    const payload = build();
    expect(payload.a[0]).toBe("## The numbers");
    expect(payload.a.join("\n")).not.toContain("Opening paragraph");
  });

  it("aligns the baseline to the same heading so the loss is visible", () => {
    const payload = build();
    expect(payload.b[0]).toBe("The numbers");
    expect(payload.b[1]).toBe("Decisions needed");
    expect(payload.b.join("\n")).not.toContain("Revenue");
  });

  it("falls back to the start when there is no table", () => {
    const payload = build({ markdown: "# Title\n\nJust prose here.\n" });
    expect(payload.a[0]).toBe("# Title");
  });

  it("clips long lines rather than letting the card overflow", () => {
    const long = `# H\n\n| ${"x".repeat(400)} |\n| --- |\n`;
    const payload = build({ markdown: long });
    expect(Math.max(...payload.a.map((l) => l.length))).toBeLessThanOrEqual(72);
  });

  it("keeps the recovered counts in a fixed order", () => {
    expect(build().r).toEqual([4, 1, 24, 9, 0, 0]);
  });

  it("survives a document with no baseline at all", () => {
    const payload = build({ baseline: "" });
    expect(payload.b).toEqual([]);
    expect(payload.a.length).toBeGreaterThan(0);
  });
});

describe("token codec", () => {
  it("round-trips a payload exactly", () => {
    const payload = build();
    expect(decode(encode(payload))).toEqual(payload);
  });

  it("produces a URL-safe token", () => {
    expect(encode(build())).toMatch(/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{43}$/);
  });

  it("stays inside the link budget for a realistic document", () => {
    expect(body(encode(build())).length).toBeLessThan(MAX_TOKEN_LENGTH);
    expect(encode(build()).length).toBeLessThan(MAX_SIGNED_TOKEN_LENGTH);
  });

  it("stays inside the budget even at maximum excerpt size", () => {
    const dense = ["# Heading", "", ...Array.from({ length: 40 }, (_, i) => `| cell ${i} | ${"v".repeat(60)} |`)].join("\n");
    const payload = build({ markdown: dense, baseline: "line\n".repeat(60) });
    expect(body(encode(payload)).length).toBeLessThan(MAX_TOKEN_LENGTH);
  });

  it("round-trips non-Latin content", () => {
    const payload = build({ markdown: "# 多言語\n\n| 列 | 値 |\n| --- | --- |\n| مرحبا | 🚀 |\n", title: "多言語" });
    expect(decode(encode(payload))?.a.join("\n")).toContain("مرحبا");
  });
});

describe("token signature", () => {
  const unsigned = (value: unknown) => gzipSync(Buffer.from(JSON.stringify(value), "utf8")).toString("base64url");

  it("refuses a token signed with another secret", () => {
    expect(decodeToken(encode(build()), "another-secret")).toBeNull();
  });

  it("refuses an old unsigned token and a forged one", () => {
    const forged = unsigned({ ...build(), h: "Anything at all, on the site's domain." });
    expect(decode(forged)).toBeNull();
    expect(decode(`${forged}.${"A".repeat(43)}`)).toBeNull();
  });

  it("refuses a tampered payload under a real signature", () => {
    const token = encode(build());
    const signature = token.slice(token.lastIndexOf(".") + 1);
    expect(decode(`${unsigned({ ...build(), h: "changed" })}.${signature}`)).toBeNull();
  });

  it("refuses everything when there is no secret", () => {
    expect(decodeToken(encode(build()), null)).toBeNull();
  });

  it("refuses a validly signed payload that is incomplete, so the page 404s instead of failing", () => {
    // Signed with the real secret, as an older route would have, but missing r and b.
    const partial: Partial<SharePayload> = build();
    delete partial.r;
    delete partial.b;
    const body = unsigned(partial);
    const signature = createHmac("sha256", SECRET).update(`papyrus-share-v1.${body}`).digest("base64url");
    expect(decode(`${body}.${signature}`)).toBeNull();
  });
});

describe("shareSecret", () => {
  it("prefers SHARE_SECRET, then AUTH_SECRET", () => {
    expect(shareSecret({ SHARE_SECRET: "a", AUTH_SECRET: "b", NODE_ENV: "production" })).toBe("a");
    expect(shareSecret({ AUTH_SECRET: "b", NODE_ENV: "production" })).toBe("b");
  });

  it("has none in production without either, and a fixed one in development and tests", () => {
    expect(shareSecret({ NODE_ENV: "production", SHARE_SECRET: " " })).toBeNull();
    expect(shareSecret({ NODE_ENV: "development" })).toBeTruthy();
    expect(shareSecret({ NODE_ENV: "test" })).toBe(shareSecret({ NODE_ENV: "development" }));
  });
});

describe("parseSharePayload", () => {
  it("accepts what buildPayload makes, and keeps only the known fields", () => {
    expect(parseSharePayload(build())).toEqual(build());
    expect(parseSharePayload({ ...build(), extra: "<script>" })).not.toHaveProperty("extra");
  });

  it("accepts a card built at every ceiling", () => {
    const long = "x".repeat(400);
    const dense = ["# Heading", "", ...Array.from({ length: 40 }, (_, i) => `| ${i} | ${long} |`)].join("\n");
    const payload = build({ filename: `${long}.pdf`, title: long, headline: long, markdown: dense, baseline: `${long}\n`.repeat(60) });
    expect(parseSharePayload(payload)).toEqual(payload);
  });

  it.each([
    ["no r", { r: undefined }],
    ["no b", { b: undefined }],
    ["no headline", { h: undefined }],
    ["an empty name", { n: " " }],
    ["a number for a line", { a: ["ok", 3] }],
    ["too few counts", { r: [1, 2] }],
    ["a negative count", { r: [-1, 0, 0, 0, 0, 0] }],
    ["an odd format", { f: "<b>" }],
    ["an overlong name", { n: "x".repeat(500) }],
    ["too many lines", { a: Array.from({ length: 100 }, () => "line") }],
    ["an overlong line", { b: ["x".repeat(73)] }],
  ])("refuses a payload with %s", (_label, change) => {
    expect(parseSharePayload({ ...build(), ...change })).toBeNull();
  });

  it.each([null, "text", 3, [], {}])("refuses %j", (value) => {
    expect(parseSharePayload(value)).toBeNull();
  });
});
