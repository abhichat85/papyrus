import { describe, expect, it } from "vitest";
import { docsSection } from "./llms";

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
