import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import plans from "../content/plans.json";
import { DEV_PLAN_POINTS, FREE_LIMITS } from "./plans";

const read = (file: string) => readFileSync(new URL(`../${file}`, import.meta.url), "utf8");
const number = new Intl.NumberFormat("en-US");

describe("the Free plan's figures", () => {
  // web/content/plans.json is generated from src/papyrus/hosted/plans.py
  // (scripts/sync_web_content.py); tests/test_web_content_sync.py pins it.
  const free = plans.free;

  it("come from the synced plans.json", () => {
    expect(FREE_LIMITS).toEqual([
      ["Pages a month", number.format(free.pages_per_month)],
      ["File size", `${free.max_file_bytes / (1024 * 1024)} MB`],
      ["Pages per document", String(free.max_pages_per_document)],
      ["Requests", `${free.requests_per_minute} a minute`],
      ["Active keys", `up to ${free.max_keys}`],
    ]);
  });

  it("are what the pricing card says", () => {
    expect(DEV_PLAN_POINTS).toContain(`${number.format(free.pages_per_month)} pages a month`);
    expect(DEV_PLAN_POINTS).toContain(`${free.max_file_bytes / (1024 * 1024)} MB, ${free.max_pages_per_document} pages per document`);
    expect(DEV_PLAN_POINTS).toContain(`${free.requests_per_minute} requests a minute, up to ${free.max_keys} keys`);
    expect(DEV_PLAN_POINTS.join(" ")).toMatch(/paid plans coming/i);
  });

  it("are not typed into /pricing or /dev by hand", () => {
    for (const page of ["app/pricing/page.tsx", "app/dev/page.tsx"]) {
      const source = read(page);
      expect(source, page).toContain("@/lib/plans");
      expect(source, page).not.toMatch(/1,000 pages|10 MB|50 pages|10 a minute/);
    }
  });

  it("match the dashboard's allowance and key limit", () => {
    const dev = read("lib/server/dev.ts");
    expect(dev).toMatch(/ALLOWANCE: number = FREE_PLAN\.pages_per_month;/);
    expect(dev).toMatch(/MAX_ACTIVE_KEYS: number = FREE_PLAN\.max_keys;/);
    // The dashboard's messages read the same constants, not typed figures.
    const actions = read("app/dashboard/actions.ts");
    expect(actions).toContain("${MAX_ACTIVE_KEYS} active keys");
    expect(actions).toContain("${MAX_NAME_LENGTH} characters");
    expect(actions).not.toMatch(/\b5 active keys|\b60 characters/);
  });
});

describe("Papyrus Dev's public copy", () => {
  it("sends Request access to the dashboard and shows no base URL", () => {
    for (const page of ["app/pricing/page.tsx", "app/dev/page.tsx"]) {
      const source = read(page);
      expect(source, page).toContain("DEV_ACCESS_URL");
      expect(source, page).not.toMatch(/run\.app|https:\/\/[^"`\s]*papyrus-api/);
    }
    expect(read("lib/site.ts")).toContain('DEV_ACCESS_URL = "/dashboard"');
  });

  it("calls the API with the same variables the docs use", () => {
    const source = read("app/dev/page.tsx");
    expect(source).toContain("$PAPYRUS_DEV_URL");
    expect(source).toContain("$PAPYRUS_DEV_KEY");
    // Not the server's own settings: PAPYRUS_API_KEY is the engine's shared-key
    // guard and PAPYRUS_API_URL the site's engine address.
    expect(source).not.toMatch(/PAPYRUS_API_(URL|KEY)|(\$|process\.env\.)PAPYRUS_API\b|(\$|process\.env\.)PAPYRUS_KEY\b/);
  });
});
