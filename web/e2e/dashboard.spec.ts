import { createHash } from "node:crypto";
import { expect, test, type Page } from "@playwright/test";
import { seriousViolations } from "./fixtures/axe";
import { DASHBOARD_DB, DASHBOARD_PORT } from "./fixtures/dashboard-env";
import { sessionCookie, testPool } from "./fixtures/dev-db";

// The signed-in dashboard, against a real Postgres and the second test
// server playwright.config.ts starts with sign-in configured. Skipped
// unless PAPYRUS_WEB_TEST_DATABASE_URL names a migrated database.

const BASE = `http://127.0.0.1:${DASHBOARD_PORT}`;
const KEY = /pap_live_[0-9A-Za-z]{43}/;

test.describe("/dashboard, signed in", () => {
  test.skip(!DASHBOARD_DB, "needs PAPYRUS_WEB_TEST_DATABASE_URL (a migrated Postgres)");
  test.use({ baseURL: BASE });

  // Per worker: opened before its tests, closed after them.
  let pool: ReturnType<typeof testPool> | null = null;
  const made: number[] = [];
  const run = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

  async function signedIn(page: Page, { invited = true, email = true } = {}) {
    const address = `e2e-${run}-${made.length}@example.com`;
    const { rows } = await pool!.query("insert into users (name, email) values ('E2E Dev', $1) returning id", [address]);
    const id: number = rows[0].id;
    made.push(id);
    if (invited) await pool!.query("insert into invites (email) values ($1)", [address]);
    await page.context().addCookies([await sessionCookie(id, email ? address : null, BASE)]);
    return { id, email: address };
  }

  test.beforeAll(() => {
    pool = testPool();
  });

  test.afterAll(async () => {
    if (!pool) return;
    await pool.query("delete from invites where email like $1", [`e2e-${run}-%`]);
    await pool.query("delete from access_requests where email like $1", [`e2e-${run}-%`]);
    await pool.query("delete from users where id = any($1)", [made]);
    await pool.end();
    pool = null;
  });

  test("a visitor with no session is sent to /signin", async ({ page }) => {
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/signin$/);
  });

  test("creates a key, shows it once, and after a reload only its prefix", async ({ page }) => {
    const { id } = await signedIn(page);
    await page.goto("/dashboard");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Your keys and usage.");
    await expect(page.getByRole("heading", { level: 2, name: "0 of 1,000 pages used this month." })).toBeVisible();
    await expect(page.getByText("Revocation takes effect within 60 seconds")).toBeVisible();

    await page.getByLabel("Key name").fill("e2e laptop");
    await page.getByRole("button", { name: "Create key" }).click();
    const shown = page.getByTestId("new-key");
    await expect(shown).toHaveText(KEY);
    const key = (await shown.textContent())!;
    await expect(page.getByText("You won't see this key again.")).toBeVisible();
    await expect(page.getByRole("button", { name: "Copy key" })).toBeVisible();
    const row = page.getByRole("row", { name: /e2e laptop/ });
    await expect(row).toContainText(`${key.slice(0, 13)}…`);

    // The database has the hash and the prefix, never the key.
    const { rows } = await pool!.query("select prefix, key_hash from api_keys where user_id = $1", [id]);
    expect(rows).toEqual([{ prefix: key.slice(0, 13), key_hash: createHash("sha256").update(key).digest("hex") }]);

    await page.reload();
    await expect(page.getByTestId("new-key")).toHaveCount(0);
    await expect(page.getByRole("row", { name: /e2e laptop/ })).toContainText(`${key.slice(0, 13)}…`);
    expect(await page.content()).not.toContain(key);
  });

  test("a valid cookie for a deleted account is signed out and sent to /signin", async ({ page }) => {
    const { id } = await signedIn(page);
    await pool!.query("delete from users where id = $1", [id]);
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/signin$/);
    const cookies = await page.context().cookies(BASE);
    expect(cookies.find((c) => c.name === "authjs.session-token")).toBeUndefined();
  });

  test("an action from a deleted account's open dashboard signs it out instead of failing", async ({ page }) => {
    const { id } = await signedIn(page);
    await page.goto("/dashboard");
    await pool!.query("delete from users where id = $1", [id]); // deleted on another device
    await page.getByLabel("Expected pages a month").fill("100");
    await page.getByRole("button", { name: "Ask for more pages" }).click();
    await expect(page).toHaveURL(/\/signin$/);
    const { rows } = await pool!.query("select count(*)::int as n from access_requests where user_id = $1", [id]);
    expect(rows[0].n).toBe(0);
  });

  test("refuses a key name over 60 characters, or one with a text-direction override", async ({ page }) => {
    await signedIn(page);
    await page.goto("/dashboard");
    await page.getByLabel("Key name").fill("x".repeat(61));
    await page.getByRole("button", { name: "Create key" }).click();
    await expect(page.getByRole("main").getByRole("alert")).toHaveText("Keep the key name to 60 characters or fewer.");
    await page.getByLabel("Key name").fill("evil\u202Egnp.exe");
    await page.getByRole("button", { name: "Create key" }).click();
    await expect(page.getByRole("main").getByRole("alert")).toContainText("text-direction marks");
    await expect(page.getByTestId("new-key")).toHaveCount(0);
    await expect(page.getByText("No active keys.")).toBeVisible();
  });

  test("revokes a key only after a second, confirming click", async ({ page }) => {
    const { id } = await signedIn(page);
    await page.goto("/dashboard");
    await page.getByLabel("Key name").fill("to revoke");
    await page.getByRole("button", { name: "Create key" }).click();
    const row = page.getByRole("row", { name: /to revoke/ });
    await expect(row).toBeVisible();

    // The first click only asks; Cancel leaves the key alone.
    await page.getByRole("button", { name: "Revoke to revoke" }).click();
    await expect(row.getByRole("group", { name: "Revoke to revoke? This can't be undone." })).toBeVisible();
    await expect(page.getByRole("button", { name: "Yes, revoke to revoke" })).toBeFocused();
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByRole("button", { name: "Revoke to revoke" })).toBeFocused();
    await page.reload();
    await expect(page.getByRole("row", { name: /to revoke/ })).toBeVisible();
    const active = await pool!.query("select count(*)::int as n from api_keys where user_id = $1 and revoked_at is null", [id]);
    expect(active.rows[0].n).toBe(1);

    await page.getByRole("button", { name: "Revoke to revoke" }).click();
    await page.getByRole("button", { name: "Yes, revoke to revoke" }).click();
    await expect(page.getByRole("row", { name: /to revoke/ })).toHaveCount(0);
    await expect(page.getByText("No active keys.")).toBeVisible();
  });

  test("shows recent calls with numbers and codes only", async ({ page }) => {
    const { id } = await signedIn(page);
    await pool!.query(
      "insert into usage_events (user_id, endpoint, format, bytes, pages, duration_ms, status) values ($1, '/v1/convert', 'pdf', 2048, 3, 1240, 200)",
      [id],
    );
    await pool!.query("insert into usage_periods (user_id, period_start, period_end, pages) values ($1, date_trunc('month', now() at time zone 'utc')::date, (date_trunc('month', now() at time zone 'utc') + interval '1 month')::date, 3)", [id]);
    await page.goto("/dashboard");
    await expect(page.getByRole("heading", { level: 2, name: "3 of 1,000 pages used this month." })).toBeVisible();
    // By name, not position: on phones the header row is hidden.
    const call = page.getByRole("table", { name: "Your most recent API calls" }).getByRole("row", { name: /\/v1\/convert/ });
    await expect(call).toContainText("/v1/convert");
    await expect(call).toContainText("pdf");
    await expect(call).toContainText("1,240 ms");
  });

  test("an uninvited account is asked to request access, and can", async ({ page }) => {
    const { id, email } = await signedIn(page, { invited: false });
    await page.goto("/dashboard");
    await expect(page.getByText("Creating keys needs an invite.")).toBeVisible();
    await expect(page.getByLabel("Key name")).toHaveCount(0);
    await expect(page.getByRole("heading", { level: 2, name: "Request access." })).toBeVisible();
    await expect(page.getByLabel("Reply-to email")).toHaveValue(email);
    await expect(page.getByTestId("invite-match")).toHaveText(`Invites are matched to ${email}, your verified GitHub email.`);
    await page.getByLabel("Expected pages a month").fill("5,000");
    await page.getByLabel(/What you're building/).fill("Search over our handbook");
    await page.getByRole("button", { name: "Request access" }).click();
    await expect(page.getByText("Thanks, we have your request.")).toBeVisible();
    const { rows } = await pool!.query("select email, monthly_pages, note from access_requests where user_id = $1", [id]);
    expect(rows).toEqual([{ email, monthly_pages: 5000, note: "Search over our handbook" }]);

    // One a day: a second request the same day is refused, and says so.
    await page.reload();
    await expect(page.getByText(/We have your access request from/)).toBeVisible();
    await page.getByRole("button", { name: "Request access" }).click();
    await expect(page.getByRole("main").getByRole("alert")).toHaveText("We already have a request from you in the last day. We'll reply by email.");
  });

  test("a session without a verified email is told why it can't create keys", async ({ page }) => {
    await signedIn(page, { email: false });
    await page.goto("/dashboard");
    await expect(page.getByText("No verified email on your GitHub account.")).toBeVisible();
    await expect(page.getByTestId("invite-match")).toContainText("no verified primary email");
    await expect(page.getByLabel("Key name")).toHaveCount(0);
  });

  test("deletes the account and its invite after the typed confirmation, and signs out", async ({ page }) => {
    const { id, email } = await signedIn(page);
    await page.goto("/dashboard");
    const remove = page.getByRole("button", { name: "Delete account" });
    await expect(remove).toBeDisabled();
    await page.getByLabel("Type delete my account to confirm").fill("delete my account");
    await remove.click();
    await expect(page).toHaveURL(`${BASE}/`);
    const { rows } = await pool!.query("select count(*)::int as n from users where id = $1", [id]);
    expect(rows[0].n).toBe(0);
    const invites = await pool!.query("select count(*)::int as n from invites where email = $1", [email]);
    expect(invites.rows[0].n).toBe(0);
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/signin$/);
  });

  test("has no serious or critical axe violations, with a key and a call shown", async ({ page }) => {
    const { id } = await signedIn(page);
    await pool!.query("insert into usage_events (user_id, endpoint, format, pages, duration_ms, status) values ($1, '/v1/chunk', 'docx', 1, 310, 200)", [id]);
    await page.goto("/dashboard");
    await page.getByLabel("Key name").fill("axe");
    await page.getByRole("button", { name: "Create key" }).click();
    await expect(page.getByTestId("new-key")).toHaveText(KEY);
    expect(await seriousViolations(page)).toEqual([]);
  });

  test.describe("at 375 px", () => {
    test.use({ viewport: { width: 375, height: 812 } });
    test("has no horizontal scroll, with a new key shown", async ({ page }) => {
      const { id } = await signedIn(page);
      await pool!.query("insert into usage_events (user_id, endpoint, format, pages, duration_ms, status) values ($1, '/v1/convert', 'pptx', 12, 5230, 200)", [id]);
      await page.goto("/dashboard");
      await page.getByLabel("Key name").fill("phone");
      await page.getByRole("button", { name: "Create key" }).click();
      await expect(page.getByTestId("new-key")).toHaveText(KEY);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
      expect(await seriousViolations(page)).toEqual([]);
    });
  });
});
