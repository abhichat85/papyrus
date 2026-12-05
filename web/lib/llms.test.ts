import { describe, expect, it } from "vitest";
import { FORMAT_PAGES } from "./format-pages";
import { docsSection, formatsSection } from "./llms";

describe("llms.txt Docs section", () => {
  it("links the docs site's own llms.txt once the docs are deployed", () => {
    const section = docsSection("https://docs.example.test");
    expect(section).toContain("(https://docs.example.test/llms.txt)");
    expect(section).toContain("(https://docs.example.test/ir)");
    expect(section).toContain("(https://docs.example.test/errors)");
  });

  it("falls back to the docs on GitHub until then", () => {
    expect(docsSection("")).toBe(docsSection(undefined));
    expect(docsSection("https://docs.example.test/")).toContain("(https://docs.example.test/llms.txt)");
    const section = docsSection(undefined);
    expect(section).not.toContain("llms.txt");
    expect(section).toContain("https://github.com/abhichat85/papyrus/blob/main/docs/IR.md");
    expect(section).toContain("https://github.com/abhichat85/papyrus/blob/main/docs/errors.md");
  });
});

describe("llms.txt Formats section", () => {
  it("lists /formats and every format page", () => {
    const section = formatsSection("https://site.test");
    expect(section).toContain("(https://site.test/formats)");
    for (const page of FORMAT_PAGES) expect(section).toContain(`(https://site.test/convert/${page.slug})`);
    expect(section.match(/\/convert\//g)).toHaveLength(10);
  });

  it("is in the site's llms.txt", async () => {
    const { readFileSync } = await import("node:fs");
    const route = readFileSync(new URL("../app/llms.txt/route.ts", import.meta.url), "utf8");
    expect(route).toContain("${formatsSection(BASE)}");
  });
});
