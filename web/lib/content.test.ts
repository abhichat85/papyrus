import { describe, expect, it } from "vitest";
import { linkBaseFor, readContent, renderMarkdown, splitTitle } from "./content";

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

  it("lets a keyboard reach tables and code blocks, which scroll sideways on a phone", () => {
    const html = renderMarkdown("| x |\n|---|\n| 1 |\n\n```\n<pre>\n```\n\n<table>");
    expect(html).toContain('<table tabindex="0">');
    expect(html).toContain('<pre tabindex="0"><code>');
    // Only the renderer's own tags: escaped HTML in the source stays text.
    expect(html.match(/tabindex/g)).toHaveLength(2);
  });

  it("resolves relative links against linkBase and leaves the rest alone", () => {
    const html = renderMarkdown(
      "[r](results/report.md) [d](./docs/IR.md) [s](/benchmark) [f](#top) [x](https://example.com) [j](javascript:alert(1))",
      { linkBase: "https://github.com/o/r/blob/main/bench/" },
    );
    expect(html).toContain('href="https://github.com/o/r/blob/main/bench/results/report.md"');
    expect(html).toContain('href="https://github.com/o/r/blob/main/bench/docs/IR.md"');
    expect(html).toContain('href="/benchmark"');
    expect(html).toContain('href="#top"');
    expect(html).toContain('href="https://example.com"');
    expect(html).not.toMatch(/href="[^"]*javascript:/i);
  });

  it("knows which repo folder each content file's links are written against", () => {
    expect(linkBaseFor("RESULTS")).toMatch(/\/blob\/main\/bench\/$/);
    expect(linkBaseFor("CHANGELOG")).toMatch(/\/blob\/main\/$/);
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
    "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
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

  it("never emits a data: URL whose destination holds raw HTML", () => {
    // CommonMark (marked 18+) does not parse "<" inside "<...>", so the
    // bracketed form is escaped text; the bare form is still a link, and "#".
    const html = renderMarkdown("[a](<data:text/html,<b>x</b>>) [b](data:text/html,<b>x</b>)");
    expect(html).not.toMatch(/(?:href|src)="[^"]*data:/i);
    expect(html).not.toContain("<b>");
  });

  it("neutralises a reference-style definition", () => {
    const html = renderMarkdown("[a][r] ![b][r]\n\n[r]: javascript:alert(1)");
    expect(html).toContain('href="#"');
    expect(html).toContain('src="#"');
    expect(html).not.toMatch(/javascript/i);
  });

  it("keeps query strings with & and relative links", () => {
    const html = renderMarkdown("[a](https://x.test/?a=1&b=2) [b](/pricing) [c](#top)");
    // "&" is entity-encoded in the attribute; the browser reads it back as "&".
    expect(html).toContain('href="https://x.test/?a=1&amp;b=2"');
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
