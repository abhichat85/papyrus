import { describe, expect, it } from "vitest";
import { SITE_PATHS } from "./site-paths";

const owns = (path: string) => new RegExp(`^(?:${SITE_PATHS})`).test(path);

describe("SITE_PATHS", () => {
  it.each(["convert", "benchmark", "changelog", "privacy", "terms", "security", "llms.txt"])(
    "the link trick leaves /%s alone",
    (path) => {
      expect(owns(path)).toBe(true);
    },
  );
  it.each(["core", "cloud", "dev", "pricing", "tools", "tools/merge-pdf", "api/convert", "s/abc"])(
    "still leaves /%s alone",
    (path) => {
      expect(owns(path)).toBe(true);
    },
  );
  it("the link trick still catches a URL", () => {
    expect(owns("https://example.com/a.pdf")).toBe(false);
    expect(owns("example.com/convert")).toBe(false);
  });
  it("does not claim a host that merely starts like a site path", () => {
    expect(owns("privacy.example.com/a.pdf")).toBe(false);
    expect(owns("convert.io/x")).toBe(false);
  });
});
