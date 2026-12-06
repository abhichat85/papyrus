import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  CAPTURE_PATH,
  DEFAULT_POSTHOG_HOST,
  EVENTS,
  EVENT_NAMES,
  analyticsUrl,
  captureBody,
  durationBand,
  formatFromName,
  posthogHost,
  sizeBucket,
  trackServer,
} from "./analytics";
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

/** A fresh copy of the module, as on a new page load, with a fake window and fetch. */
async function pageLoad(href = "https://papyrus.test/convert/pdf?file=secret.pdf#top") {
  vi.resetModules();
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () => new Response("{}"));
  vi.stubGlobal("fetch", fetch);
  vi.stubGlobal("window", { location: { href } });
  const analytics = await import("./analytics");
  const sent = () =>
    fetch.mock.calls.map(([url, init]) => ({ url, init: init!, body: JSON.parse(init!.body as string) }));
  return { analytics, fetch, sent, go: (next: string) => vi.stubGlobal("window", { location: { href: next } }) };
}

describe("track() and trackPageview() in the browser", () => {
  beforeEach(() => vi.stubEnv("NEXT_PUBLIC_POSTHOG_KEY", "phc_test"));
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("sends nothing at all without a key", async () => {
    vi.stubEnv("NEXT_PUBLIC_POSTHOG_KEY", "");
    const { analytics, fetch } = await pageLoad();
    analytics.trackPageview();
    analytics.track("tool_used", { slug: "merge-pdf" });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("sends a $pageview to the same-origin path with the reduced address and nothing else", async () => {
    const { analytics, sent } = await pageLoad("https://papyrus.test/https:/arxiv.org/pdf/2401.00001?x=1#y");
    analytics.trackPageview();
    const [{ url, init, body }] = sent();
    expect(url).toBe(CAPTURE_PATH);
    expect(init).toMatchObject({ method: "POST", credentials: "omit", keepalive: true });
    expect(body).toEqual({
      api_key: "phc_test",
      event: "$pageview",
      distinct_id: body.distinct_id,
      properties: {
        $current_url: "https://papyrus.test/[link]",
        $pathname: "/[link]",
        $process_person_profile: false,
        $geoip_disable: true,
      },
    });
    expect(JSON.stringify(body)).not.toMatch(/arxiv|secret|referrer|\$ip|title/);
  });

  it("sends a custom event with exactly its declared properties plus the reduced path", async () => {
    const { analytics, sent } = await pageLoad();
    analytics.track("conversion_failed", { format: "pdf", size: "<100KB", code: "file_too_large", entry: "format" });
    expect(sent()[0].body.properties).toEqual({
      format: "pdf",
      size: "<100KB",
      code: "file_too_large",
      entry: "format",
      $current_url: "https://papyrus.test/convert/pdf",
      $pathname: "/convert/pdf",
      $process_person_profile: false,
      $geoip_disable: true,
    });
  });

  it("keeps one in-memory id within a page load, across client-side navigation, and a new one on the next load", async () => {
    const first = await pageLoad("https://papyrus.test/");
    first.analytics.trackPageview();
    first.go("https://papyrus.test/s/H4sIAAAA");
    first.analytics.trackPageview();
    const [a, b] = first.sent().map((call) => call.body);
    expect(a.distinct_id).toMatch(/^[0-9a-f]{32}$/);
    expect(b.distinct_id).toBe(a.distinct_id);
    expect(b.properties.$pathname).toBe("/s/[token]");

    const second = await pageLoad("https://papyrus.test/");
    second.analytics.trackPageview();
    expect(second.sent()[0].body.distinct_id).not.toBe(a.distinct_id);
  });

  it("never throws when fetch rejects or throws", async () => {
    const { analytics, fetch } = await pageLoad();
    fetch.mockRejectedValueOnce(new Error("network down"));
    expect(() => analytics.trackPageview()).not.toThrow();
    fetch.mockImplementationOnce(() => {
      throw new Error("blocked");
    });
    expect(() => analytics.track("share_created", { format: "pdf" })).not.toThrow();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });

  it("sends nothing for an address it cannot parse", async () => {
    const { analytics, fetch } = await pageLoad("::");
    analytics.trackPageview();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("writes no cookie and no storage", () => {
    const source = readFileSync(new URL("./analytics.ts", import.meta.url), "utf8");
    expect(source).not.toMatch(/document\.cookie|(?:localStorage|sessionStorage|indexedDB)\./);
  });
});

describe("captureBody", () => {
  it("has no page properties for a server event", () => {
    expect(captureBody("k", "api_key_created", "id", { plan: "free" })).toEqual({
      api_key: "k",
      event: "api_key_created",
      distinct_id: "id",
      properties: { plan: "free", $process_person_profile: false, $geoip_disable: true },
    });
  });
});

describe("posthogHost", () => {
  it("defaults to PostHog Cloud US and accepts only an https origin", () => {
    expect(DEFAULT_POSTHOG_HOST).toBe("https://us.i.posthog.com");
    expect(posthogHost(undefined)).toBe(DEFAULT_POSTHOG_HOST);
    expect(posthogHost("")).toBe(DEFAULT_POSTHOG_HOST);
    expect(posthogHost("https://eu.i.posthog.com/")).toBe("https://eu.i.posthog.com");
    expect(posthogHost("http://eu.i.posthog.com")).toBe(DEFAULT_POSTHOG_HOST);
    expect(posthogHost("not a url")).toBe(DEFAULT_POSTHOG_HOST);
  });
});

describe("the site's page views", () => {
  it("come from <SiteAnalytics />, with no third-party script", () => {
    const layout = readFileSync(new URL("../app/layout.tsx", import.meta.url), "utf8");
    const wrapper = readFileSync(new URL("../components/SiteAnalytics.tsx", import.meta.url), "utf8");
    expect(layout).toContain("<SiteAnalytics />");
    expect(layout).not.toMatch(/<Analytics\b|<script\b/);
    expect(wrapper).toContain("trackPageview()");
    expect(wrapper).toContain("usePathname()");
  });

  it("no longer use @vercel/analytics or posthog-js", () => {
    const pkg = readFileSync(new URL("../package.json", import.meta.url), "utf8");
    expect(pkg).not.toContain("@vercel/analytics");
    expect(pkg).not.toContain("posthog");
  });
});

describe("the /ingest rewrite", () => {
  it("proxies only the capture path, to PostHog's capture endpoint", async () => {
    const config = (await import("../next.config")).default;
    const rules = (await config.rewrites!()) as { afterFiles: { source: string; destination: string }[] };
    expect(rules.afterFiles).toEqual([{ source: "/ingest/i/v0/e", destination: "https://us.i.posthog.com/i/v0/e/" }]);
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
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  function stubFetch() {
    const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async () => new Response("{}"));
    vi.stubGlobal("fetch", fetch);
    return fetch;
  }

  it("sends nothing without a key", async () => {
    vi.stubEnv("POSTHOG_KEY", "");
    vi.stubEnv("NEXT_PUBLIC_POSTHOG_KEY", "");
    const fetch = stubFetch();
    await trackServer("api_key_created", { plan: "free" });
    expect(fetch).not.toHaveBeenCalled();
  });

  it("posts the event straight to PostHog, anonymous, with a fresh id per event and no page", async () => {
    vi.stubEnv("POSTHOG_KEY", "");
    vi.stubEnv("NEXT_PUBLIC_POSTHOG_KEY", "phc_public");
    const fetch = stubFetch();
    await trackServer("api_key_created", { plan: "free" });
    await trackServer("api_key_created", { plan: "free" });
    const [[url, init], [, second]] = fetch.mock.calls as [string, RequestInit][];
    expect(url).toBe("https://us.i.posthog.com/i/v0/e/");
    const body = JSON.parse(init.body as string);
    expect(body).toEqual({
      api_key: "phc_public",
      event: "api_key_created",
      distinct_id: body.distinct_id,
      properties: { plan: "free", $process_person_profile: false, $geoip_disable: true },
    });
    expect(JSON.parse(second.body as string).distinct_id).not.toBe(body.distinct_id);
  });

  it("prefers POSTHOG_KEY and POSTHOG_HOST on the server", async () => {
    vi.stubEnv("POSTHOG_KEY", "phc_server");
    vi.stubEnv("POSTHOG_HOST", "https://eu.i.posthog.com");
    const fetch = stubFetch();
    await trackServer("api_key_created", { plan: "free" });
    const [[url, init]] = fetch.mock.calls as [string, RequestInit][];
    expect(url).toBe("https://eu.i.posthog.com/i/v0/e/");
    expect(JSON.parse(init.body as string).api_key).toBe("phc_server");
  });

  it("never throws, even when the request fails", async () => {
    vi.stubEnv("POSTHOG_KEY", "phc_server");
    stubFetch().mockRejectedValueOnce(new Error("network down"));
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
    for (const file of ["SiteNavBar.tsx", "SiteFooter.tsx", "ProductsMenu.tsx"]) {
      const text = readFileSync(new URL(`../components/${file}`, import.meta.url), "utf8");
      expect(text, file).not.toMatch(/<a\b[^>]*href=(?:"\/|\{BENCHMARK_URL\})/);
    }
  });
});
