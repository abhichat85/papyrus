import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { FormatSponsorSlot, LinkSponsorSlot } from "../components/Sponsors";
import { afterEach, vi } from "vitest";
import {
  EXCLUDED_SPONSORS,
  FORMAT_SLOTS,
  LINK_SLOT,
  SLOTS,
  SPONSOR_LINE_LIMIT,
  STRIP,
  sponsorHref,
  usableSponsor,
} from "./sponsors";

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

describe("configured sponsors", () => {
  it("never include a document-parsing competitor", () => {
    const names = [
      ...STRIP,
      ...Object.values(SLOTS),
      ...(LINK_SLOT ? [LINK_SLOT] : []),
      ...Object.values(FORMAT_SLOTS),
    ].map((sponsor) => sponsor!.name.toLowerCase());
    for (const excluded of EXCLUDED_SPONSORS) {
      expect(names).not.toContain(excluded.toLowerCase());
    }
  });
});

describe("empty slots", () => {
  it("render nothing", () => {
    expect(renderToStaticMarkup(createElement(LinkSponsorSlot))).toBe("");
    expect(renderToStaticMarkup(createElement(FormatSponsorSlot, { slug: "pdf" }))).toBe("");
  });
});

describe("the sponsor line limit", () => {
  afterEach(() => vi.restoreAllMocks());
  const href = "https://acme.dev";

  it("keeps a line under the limit", () => {
    const sponsor = { name: "Acme", line: "x".repeat(SPONSOR_LINE_LIMIT - 1), href };
    expect(usableSponsor(sponsor, "s")).toBe(sponsor);
  });

  it("drops a line at or over the limit, with a warning, instead of showing it", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    expect(usableSponsor({ name: "Acme", line: "x".repeat(SPONSOR_LINE_LIMIT), href }, "s")).toBeNull();
    expect(warn).toHaveBeenCalledOnce();
  });

  it("treats a missing sponsor as empty", () => {
    expect(usableSponsor(null, "s")).toBeNull();
    expect(usableSponsor(undefined, "s")).toBeNull();
  });
});
