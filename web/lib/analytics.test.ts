import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { EVENTS, EVENT_NAMES, durationBand, formatFromName, sizeBucket } from "./analytics";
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
      for (const match of text.matchAll(/\btrack\(\s*"([a-z_]+)"\s*,\s*\{([^}]*)\}/g)) {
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
      for (const match of text.matchAll(/\btrack\(\s*"([a-z_]+)"\s*,\s*\{([^}]*)\}/g)) {
        if (match[1] !== "sponsor_clicked") expect(match[2]).not.toMatch(/sponsor/);
      }
    }
  });
});

describe("/privacy", () => {
  it("lists exactly the events in EVENTS", () => {
    const section = PRIVACY_SECTIONS.find((s) => s.items?.some((item) => item.lead === EVENT_NAMES[0]));
    expect(section?.items?.map((item) => item.lead)).toEqual(EVENT_NAMES);
  });
});
