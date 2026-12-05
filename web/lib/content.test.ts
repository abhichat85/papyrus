import { describe, expect, it } from "vitest";
import { readContent, renderMarkdown, splitTitle } from "./content";

describe("renderMarkdown", () => {
  it("renders headings and tables and strips scripts", () => {
    const html = renderMarkdown("# A\n\n| x |\n|---|\n| 1 |\n\n<script>alert(1)</script>");
    expect(html).toContain("<h1");
    expect(html).toContain("<table");
    expect(html).not.toContain("<script");
  });

  it("neutralises inline HTML, event handlers and javascript: links", () => {
    const html = renderMarkdown(
      '<img src=x onerror="alert(1)"> [a](javascript:alert(1)) ![b](JaVaScRiPt:alert(2)) <b onclick="x()">hi</b>',
    );
    expect(html).not.toMatch(/<img[^>]*onerror/i);
    expect(html).not.toMatch(/<b[^>]*onclick/i);
    expect(html).not.toMatch(/href="\s*javascript:/i);
    expect(html).not.toMatch(/src="\s*javascript:/i);
  });

  it("keeps ordinary links and code spans", () => {
    const html = renderMarkdown("[x](https://example.com) and `<td>`");
    expect(html).toContain('href="https://example.com"');
    expect(html).toContain("&lt;td&gt;");
  });

  it("can shift headings down a level", () => {
    expect(renderMarkdown("## A", { shiftHeadings: 1 })).toContain("<h3");
  });
});

describe("unsafe URLs", () => {
  const bad = [
    "javascript&colon;alert(1)",
    "javascript&#58;alert(1)",
    "javascript&#x3a;alert(1)",
    "javascript&Tab;:alert(1)",
    "java&NewLine;script:alert(1)",
    " JaVaScRiPt:alert(1)",
    "data:text/html,<b>x</b>",
    "vbscript:msgbox(1)",
  ];
  for (const url of bad) {
    it(`neutralises ${JSON.stringify(url)} as a link and an image`, () => {
      const html = renderMarkdown(`[a](<${url}>) ![b](<${url}>)`);
      expect(html).toContain('href="#"');
      expect(html).toContain('src="#"');
      expect(html).not.toMatch(/(?:href|src)="[^"#]*(?:script|data:|&colon;|&#)/i);
    });
  }

  it("neutralises a reference-style definition", () => {
    const html = renderMarkdown("[a][r] ![b][r]\n\n[r]: javascript:alert(1)");
    expect(html).toContain('href="#"');
    expect(html).toContain('src="#"');
    expect(html).not.toMatch(/javascript/i);
  });

  it("keeps query strings with & and relative links", () => {
    const html = renderMarkdown("[a](https://x.test/?a=1&b=2) [b](/pricing) [c](#top)");
    expect(html).toContain("a=1&b=2");
    expect(html).toContain('href="/pricing"');
    expect(html).toContain('href="#top"');
  });
});

describe("splitTitle", () => {
  it("separates the first heading from the body", () => {
    expect(splitTitle("# Hello\n\nbody")).toEqual({ title: "Hello", body: "body" });
  });
});

describe("readContent", () => {
  it("reads every synced file", () => {
    for (const name of ["RESULTS", "PROFILE", "CHANGELOG", "SECURITY"] as const) {
      expect(readContent(name).length).toBeGreaterThan(400);
    }
  });
});
