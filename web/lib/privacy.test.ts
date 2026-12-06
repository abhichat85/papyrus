import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { EVENTS, EVENT_NAMES, analyticsUrl } from "./analytics";
import { LINK_CACHE_HOURS } from "./server/convert-link";
import { PRIVACY_SECTIONS, PRIVACY_TEXT, PROPERTY_NOTES, TERMS_TEXT } from "./privacy";

const repo = (file: string) => readFileSync(new URL(`../../${file}`, import.meta.url), "utf8");

describe("/privacy", () => {
  it("states the link cache duration the code actually uses", () => {
    expect(PRIVACY_TEXT).toContain(`${LINK_CACHE_HOURS} hours`);
  });

  it("states the edge cache header the link route actually sends", () => {
    const route = readFileSync(new URL("../app/api/link/[...link]/route.ts", import.meta.url), "utf8");
    expect(route).toContain(`s-maxage=${LINK_CACHE_HOURS * 3600}`);
  });

  it("lists every analytics event the site sends, and what each carries", () => {
    for (const name of EVENT_NAMES) {
      expect(PRIVACY_TEXT).toContain(name);
      for (const property of EVENTS[name]) expect(PRIVACY_TEXT).toContain(property);
    }
  });

  it("states the page-path patterns analyticsUrl actually records", () => {
    expect(analyticsUrl("https://p.test/https:/x.com/a.pdf")).toBe("https://p.test/[link]");
    expect(analyticsUrl("https://p.test/s/abc")).toBe("https://p.test/s/[token]");
    expect(PRIVACY_TEXT).toContain("reduced to the pattern /[link], and a share link to /s/[token]");
    expect(PRIVACY_TEXT).toContain("with any query string or fragment removed");
  });

  it("describes PostHog as the code actually sends to it", () => {
    const analytics = readFileSync(new URL("./analytics.ts", import.meta.url), "utf8");
    expect(PRIVACY_TEXT).not.toContain("Vercel Web Analytics");
    expect(PRIVACY_TEXT).toContain("PostHog Cloud in the US");
    expect(analytics).toContain('DEFAULT_POSTHOG_HOST = "https://us.i.posthog.com"');
    expect(PRIVACY_TEXT).toContain("It sets no cookie and stores nothing in your browser");
    expect(PRIVACY_TEXT).toContain("lives only in the page's memory");
    expect(analytics).toContain("let pageLoadId: string | null = null;");
    expect(PRIVACY_TEXT).toContain("every event is sent as anonymous");
    expect(analytics).toContain("$process_person_profile: false");
    expect(PRIVACY_TEXT).toContain("asks PostHog not to look up a location");
    expect(analytics).toContain("$geoip_disable: true");
    expect(PRIVACY_TEXT).toContain("The events go to the site's own domain");
    expect(analytics).toContain('CAPTURE_PATH = "/ingest/i/v0/e"');
    expect(PRIVACY_TEXT).toContain("no PostHog script is loaded");
  });

  it("explains every declared analytics property", () => {
    for (const name of EVENT_NAMES) {
      for (const property of EVENTS[name]) expect(PROPERTY_NOTES[property], `${name}.${property}`).toBeTruthy();
    }
  });

  it("states the link cache as freshness, not as a guaranteed deletion time", () => {
    expect(PRIVACY_TEXT).toContain(`fresh for ${LINK_CACHE_HOURS} hours`);
    expect(PRIVACY_TEXT).toContain("until the provider evicts it");
    expect(PRIVACY_TEXT).not.toMatch(/up to \d+ hours after/);
  });

  it("does not claim no copy of a share link exists, and names the request logs", () => {
    expect(PRIVACY_TEXT).not.toMatch(/no copy is kept/i);
    expect(PRIVACY_TEXT).toContain("request logs");
  });

  it("never claims nothing is stored", () => {
    expect(PRIVACY_TEXT).not.toMatch(/nothing is stored|nothing stored/i);
    expect(TERMS_TEXT).not.toMatch(/nothing is stored|nothing stored/i);
  });

  it("says uploads are never stored, and uses no LLM or AI-free wording", () => {
    expect(PRIVACY_TEXT).toContain("uploads are never stored");
    expect(PRIVACY_TEXT).not.toMatch(/no AI/i);
  });

  it("names the local way to run everything", () => {
    expect(PRIVACY_TEXT).toContain("docker compose up");
  });
});

describe("/privacy: Papyrus Dev accounts", () => {
  const accounts = PRIVACY_SECTIONS.find((section) => section.id === "accounts")!;
  const text = [accounts.title, ...accounts.paragraphs, ...(accounts.items ?? []).map((i) => `${i.lead} ${i.text}`), ...(accounts.after ?? [])].join("\n");
  const schema = repo("deploy/sql/001_dev_beta.sql");
  const dev = repo("web/lib/server/dev.ts");
  const evidence = repo("docs/privacy-evidence.md");

  it("describes accounts as they are now, in the present tense", () => {
    expect(text).toContain("You can delete your account from the dashboard");
    expect(text).not.toMatch(/will be able to|once Papyrus Dev opens|when accounts exist|GitHub issue/i);
  });

  it("names everything deletion removes, and the code deletes exactly that", () => {
    const deletion = (accounts.after ?? []).find((line) => line.startsWith("You can delete your account"))!;
    for (const thing of ["email", "GitHub link", "keys", "usage records", "access requests", "invite"]) {
      expect(deletion, thing).toContain(thing);
    }
    // Deleted in deleteAccount's transaction...
    for (const statement of ["delete from invites", "delete from access_requests", "delete from users"]) {
      expect(dev).toContain(statement);
    }
    // ...and gone with the users row.
    for (const table of ["accounts", "api_keys", "usage_periods", "usage_events"]) {
      const body = new RegExp(`create table ${table} \\(([\\s\\S]*?)\\n\\);`).exec(schema)?.[1] ?? "";
      expect(body, table).toMatch(/references users \(id\) on delete cascade/);
    }
  });

  it("states the usage-record retention the engine enforces", () => {
    expect(repo("src/papyrus/hosted/gate.py")).toContain("USAGE_RETENTION = timedelta(days=90)");
    expect(text).toContain("90 days");
  });

  it("does not claim GitHub tokens are kept", () => {
    expect(repo("web/lib/server/auth-setup.ts")).toMatch(/access_token: undefined, refresh_token: undefined, id_token: undefined/);
    expect(text).toContain("We do not keep GitHub's sign-in tokens");
  });

  it("covers people on the invite list who have not signed in", () => {
    expect(text).toContain("before you sign in");
    expect(text).not.toMatch(/nothing here applies unless you/i);
  });

  it("says the stored name falls back to the GitHub username, as Auth.js's provider does", () => {
    expect(text).toContain("or your GitHub username if you have none");
  });

  it("discloses the account-linked API log lines the gate writes, and that they outlive deletion", () => {
    const gate = repo("src/papyrus/hosted/gate.py");
    expect(gate).toContain('"account=%s key=%s endpoint=%s status=%d pages=%d ms=%d request_id=%s"');
    expect(gate).toContain('"unusual_usage account=%d pages_today=%d"');
    expect(repo("src/papyrus/hosted/billing.py")).toContain("usage record failed (%s) account=%d");
    expect(text).toContain("API log lines");
    expect(text).toContain("stay in Google Cloud Logging");
    expect(PRIVACY_TEXT).toContain("they stay in Google Cloud Logging under its retention, also after an account is deleted");
  });

  it("has an evidence row for each thing an account holds", () => {
    for (const item of accounts.items ?? []) {
      expect(evidence, item.lead).toContain(`| Papyrus Dev account: ${item.lead}.`);
    }
    expect(evidence).toContain("| Papyrus Dev account deletion.");
    expect(evidence).not.toContain("Not built yet.");
  });
});

describe("/terms", () => {
  it("names the license that governs the code", () => {
    expect(TERMS_TEXT).toContain("Apache-2.0");
  });
});
