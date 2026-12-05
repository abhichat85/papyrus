import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it, vi } from "vitest";
import { EVENTS, EVENT_NAMES, analyticsEvent, analyticsUrl, durationBand, formatFromName, sizeBucket, trackServer } from "./analytics";

const serverTrack = vi.hoisted(() => vi.fn(async () => {}));
vi.mock("@vercel/analytics/server", () => ({ track: serverTrack }));
import { PRIVACY_SECTIONS } from "./privacy";

describe("EVENTS", () => {
  it("is exactly the strategy's events and properties", () => {
    expect(EVENTS).toEqual({
      conversion_started: ["format", "size", "entry"],
      conversion_completed: ["format", "size", "duration", "outcome", "entry", "signed_in"],
      conversion_failed: ["format", "size", "code", "entry"],
      output_copied: ["source", "format"],
      output_downloaded: ["kind", "format"],
      batch_started: ["files", "entry"],
      batch_completed: ["files", "failed", "entry"],
      zip_downloaded: ["kind", "files"],
      url_converted: ["format", "view"],
      share_created: ["format"],
      tool_used: ["slug"],
      sponsor_clicked: ["sponsor", "slot"],
      docs_viewed: ["page"],
      api_key_created: ["plan"],
    });
  });

  it("drops the old events with no aliases", () => {
    expect(EVENT_NAMES).not.toContain("file_converted");
    expect(EVENT_NAMES).not.toContain("copied_for_ai");
  });

  it("matches the docs site's copy of docs_viewed", () => {
    const docs = readFileSync(new URL("../../docs-site/lib/analytics.ts", import.meta.url), "utf8");
    expect(docs).toContain(`docs_viewed: ${JSON.stringify(EVENTS.docs_viewed)}`);
  });
});

describe("analyticsUrl", () => {
  const site = "https://papyrus.test";

  it.each([
    "/https://arxiv.org/pdf/2401.00001",
    "/https:/arxiv.org/pdf/2401.00001",
    "/http:/example.com/report.pdf",
    "/arxiv.org/abs/2401.00001",
    "/privacy.example.com/a.pdf",
    "/example.com/convert",
  ])("reduces the link page %s to /[link]", (path) => {
    expect(analyticsUrl(`${site}${path}`)).toBe(`${site}/[link]`);
  });

  it("reduces a share link to /s/[token]", () => {
    expect(analyticsUrl(`${site}/s/H4sIAAAAAAAAA3WOwQrCMBBEf2XZsxdF`)).toBe(`${site}/s/[token]`);
    expect(analyticsUrl(`${site}/s/abc?x=1#y`)).toBe(`${site}/s/[token]`);
  });

  it.each(["/signin", "/dashboard"])("keeps the Papyrus Dev page %s as it is", (path) => {
    expect(analyticsUrl(`${site}${path}?error=AccessDenied`)).toBe(`${site}${path}`);
  });

  it("drops query strings and fragments", () => {
    expect(analyticsUrl(`${site}/https://example.com/article?format=md`)).toBe(`${site}/[link]`);
    expect(analyticsUrl(`${site}/convert?file=secret.pdf#top`)).toBe(`${site}/convert`);
    expect(analyticsUrl(`${site}/?q=secret`)).toBe(`${site}/`);
  });

  it.each(["/", "/convert", "/convert/pdf", "/convert/website", "/formats", "/pricing", "/privacy", "/tools/merge-pdf", "/sponsor", "/benchmark"])(
    "keeps the site's own page %s",
    (path) => {
      expect(analyticsUrl(`${site}${path}`)).toBe(`${site}${path}`);
    },
  );

  it("returns null for an address it cannot parse", () => {
    expect(analyticsUrl("not a url")).toBeNull();
  });
});

describe("analyticsEvent", () => {
  it("keeps the event type and reduces the address", () => {
    expect(analyticsEvent({ type: "event", url: "https://papyrus.test/https:/x.com/file.pdf?a=1" })).toEqual({
      type: "event",
      url: "https://papyrus.test/[link]",
    });
    expect(analyticsEvent({ type: "pageview", url: "::" })).toBeNull();
  });
});

describe("the site's <Analytics />", () => {
  it("is given analyticsEvent as beforeSend", () => {
    const layout = readFileSync(new URL("../app/layout.tsx", import.meta.url), "utf8");
    const wrapper = readFileSync(new URL("../components/SiteAnalytics.tsx", import.meta.url), "utf8");
    expect(layout).toContain("<SiteAnalytics />");
    expect(layout).not.toMatch(/<Analytics\b/);
    expect(wrapper).toContain("<Analytics beforeSend={analyticsEvent} />");
  });
});

describe("durationBand", () => {
  it("bands at 1 s, 5 s and 20 s", () => {
    expect(durationBand(0)).toBe("<1s");
    expect(durationBand(999)).toBe("<1s");
    expect(durationBand(1000)).toBe("1-5s");
    expect(durationBand(4999)).toBe("1-5s");
    expect(durationBand(5000)).toBe("5-20s");
    expect(durationBand(19999)).toBe("5-20s");
    expect(durationBand(20000)).toBe(">20s");
  });
});

describe("sizeBucket", () => {
  it("is unchanged", () => {
    expect(sizeBucket(1)).toBe("<100KB");
    expect(sizeBucket(200 * 1024)).toBe("100KB-1MB");
    expect(sizeBucket(2 * 1024 * 1024)).toBe("1-5MB");
    expect(sizeBucket(9 * 1024 * 1024)).toBe(">5MB");
  });
});

describe("formatFromName", () => {
  it("returns the engine's format family, never the name", () => {
    expect(formatFromName("Annual Report.PDF")).toBe("pdf");
    expect(formatFromName("a.docm")).toBe("docx");
    expect(formatFromName("a.py")).toBe("code");
    expect(formatFromName("a.md")).toBe("markdown");
    expect(formatFromName("a.png")).toBe("image");
    expect(formatFromName("secret-plan")).toBe("other");
    expect(formatFromName("x.unknownext")).toBe("other");
  });
});

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((entry) => {
    const full = path.join(dir, entry);
    if (statSync(full).isDirectory()) return sources(full);
    return /\.(ts|tsx)$/.test(entry) && !/\.test\./.test(entry) ? [full] : [];
  });
}

describe("track() call sites", () => {
  const root = new URL("..", import.meta.url).pathname;
  const files = [...sources(path.join(root, "components")), ...sources(path.join(root, "app"))];

  it("never carry a name, filename, url, domain or href", () => {
    const offenders: string[] = [];
    let calls = 0;
    for (const file of files) {
      const text = readFileSync(file, "utf8");
      for (const match of text.matchAll(/\btrack(?:Server)?\(\s*"([a-z_]+)"\s*,\s*\{([^}]*)\}/g)) {
        calls += 1;
        const keys = [...match[2].matchAll(/(?:^|,)\s*([A-Za-z_]+)\s*(?::|(?=,|$))/g)].map((m) => m[1]);
        for (const key of keys) {
          if (["name", "filename", "url", "domain", "href"].includes(key)) offenders.push(`${file}: ${match[1]}.${key}`);
        }
      }
    }
    expect(calls).toBeGreaterThan(5);
    expect(offenders).toEqual([]);
  });

  it("only name sponsors on sponsor_clicked", () => {
    for (const file of files) {
      const text = readFileSync(file, "utf8");
      for (const match of text.matchAll(/\btrack(?:Server)?\(\s*"([a-z_]+)"\s*,\s*\{([^}]*)\}/g)) {
        if (match[1] !== "sponsor_clicked") expect(match[2]).not.toMatch(/sponsor/);
      }
    }
  });
});

describe("trackServer", () => {
  it("sends the event with @vercel/analytics/server", async () => {
    serverTrack.mockClear();
    await trackServer("api_key_created", { plan: "free" });
    expect(serverTrack).toHaveBeenCalledWith("api_key_created", { plan: "free" });
  });

  it("never throws, even when Vercel's track does", async () => {
    serverTrack.mockRejectedValueOnce(new Error("network down"));
    await expect(trackServer("api_key_created", { plan: "free" })).resolves.toBeUndefined();
  });

  it("is what the dashboard sends api_key_created with, carrying only the plan", () => {
    const actions = readFileSync(new URL("../app/dashboard/actions.ts", import.meta.url), "utf8");
    expect(actions).toMatch(/trackServer\("api_key_created", \{ plan: [^,}]+ \}\)/);
  });
});

describe("/privacy", () => {
  it("lists exactly the events in EVENTS", () => {
    const section = PRIVACY_SECTIONS.find((s) => s.items?.some((item) => item.lead === EVENT_NAMES[0]));
    expect(section?.items?.map((item) => item.lead)).toEqual(EVENT_NAMES);
  });
});

describe("the referrer gate", () => {
  it("sends Referrer-Policy: strict-origin on every path", async () => {
    const config = (await import("../next.config")).default;
    const rules = await config.headers!();
    const all = rules.find((rule) => rule.source === "/:path*");
    expect(all?.headers).toContainEqual({ key: "Referrer-Policy", value: "strict-origin" });
  });

  it("sends X-Content-Type-Options: nosniff on every path", async () => {
    const config = (await import("../next.config")).default;
    const rules = await config.headers!();
    const all = rules.find((rule) => rule.source === "/:path*");
    expect(all?.headers).toContainEqual({ key: "X-Content-Type-Options", value: "nosniff" });
  });

  it("keeps SiteNav and SiteFooter free of plain anchors to site pages", () => {
    for (const file of ["SiteNav.tsx", "SiteFooter.tsx", "ProductsMenu.tsx"]) {
      const text = readFileSync(new URL(`../components/${file}`, import.meta.url), "utf8");
      expect(text, file).not.toMatch(/<a\b[^>]*href=(?:"\/|\{BENCHMARK_URL\})/);
    }
  });
});
