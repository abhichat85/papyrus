import { describe, expect, it } from "vitest";
import { sponsorHref } from "./sponsors";

describe("sponsorHref", () => {
  it("adds UTM tags and keeps the sponsor's own parameters", () => {
    const href = sponsorHref({ name: "Acme", line: "", href: "https://acme.dev/start?ref=x" }, "tools-strip");
    const url = new URL(href);
    expect(url.searchParams.get("ref")).toBe("x");
    expect(url.searchParams.get("utm_source")).toBe("papyrus");
    expect(url.searchParams.get("utm_campaign")).toBe("tools-strip");
  });

  it("leaves a link it cannot parse alone", () => {
    expect(sponsorHref({ name: "Acme", line: "", href: "not a url" }, "x")).toBe("not a url");
  });
});
