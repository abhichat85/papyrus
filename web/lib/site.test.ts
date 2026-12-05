import { describe, expect, it } from "vitest";
import { GITHUB, docsUrl } from "./site";

describe("docsUrl", () => {
  it("uses NEXT_PUBLIC_DOCS_URL without a trailing slash", () => {
    expect(docsUrl("https://docs.example.test/")).toBe("https://docs.example.test");
    expect(docsUrl("https://docs.example.test")).toBe("https://docs.example.test");
  });

  it("falls back to the README when the variable is unset or empty", () => {
    expect(docsUrl(undefined)).toBe(`${GITHUB}#readme`);
    expect(docsUrl("")).toBe(`${GITHUB}#readme`);
    expect(docsUrl("   ")).toBe(`${GITHUB}#readme`);
  });
});
