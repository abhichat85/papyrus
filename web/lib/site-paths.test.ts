import { describe, expect, it } from "vitest";
import { SITE_PATHS } from "./site-paths";

const owns = (path: string) => new RegExp(`^(?:${SITE_PATHS})`).test(path);

describe("SITE_PATHS", () => {
  it.each(["convert", "benchmark", "changelog", "privacy", "terms", "security", "llms.txt", "formats", "sponsor"])(
    "the link trick leaves /%s alone",
    (path) => {
      expect(owns(path)).toBe(true);
    },
  );
  it.each(["core", "cloud", "dev", "pricing", "tools", "tools/merge-pdf", "api/convert", "ingest/i/v0/e", "s/abc", "signin", "dashboard", "api/auth/callback/github"])(
    "still leaves /%s alone",
    (path) => {
      expect(owns(path)).toBe(true);
    },
  );
  it.each(["convert/pdf", "convert/chatgpt-claude", "convert/website", "convert/pdf/opengraph-image"])(
    "the link trick leaves the format page /%s alone",
    (path) => {
      expect(owns(path)).toBe(true);
    },
  );
  it.each(["favicon.ico", "icon.svg", "apple-icon.png"])("the link trick leaves the site icon /%s alone", (path) => {
    expect(owns(path)).toBe(true);
  });
  it("the link trick still catches a URL", () => {
    expect(owns("https://example.com/a.pdf")).toBe(false);
    expect(owns("example.com/convert")).toBe(false);
  });
  it("does not claim a host that merely starts like a site path", () => {
    expect(owns("privacy.example.com/a.pdf")).toBe(false);
    expect(owns("convert.io/x")).toBe(false);
    expect(owns("formats.example.com/a.pdf")).toBe(false);
    expect(owns("signin.example.com/a.pdf")).toBe(false);
    expect(owns("dashboard.example.com/a.pdf")).toBe(false);
  });
});
