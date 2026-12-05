import type { Server } from "node:http";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { startDbProxy } from "@/e2e/fixtures/db-proxy";
import { KEY_PATTERN, displayPrefix, hashKey } from "@/lib/keys";

/**
 * Papyrus Dev's data layer against a real, migrated Postgres. Skipped unless
 * PAPYRUS_WEB_TEST_DATABASE_URL names one (CI's `hosted` job sets it). The
 * production driver (Neon's, over WebSockets) is used as is, through the
 * local proxy in e2e/fixtures/db-proxy.ts.
 */
const DATABASE_URL = process.env.PAPYRUS_WEB_TEST_DATABASE_URL?.trim();

type Dev = typeof import("./dev");
type Db = typeof import("./db")["sql"];

describe.skipIf(!DATABASE_URL)("Papyrus Dev data (Postgres)", () => {
  let dev: Dev;
  let sql: Db;
  let proxy: Server;
  const users: number[] = [];
  const emails: string[] = [];
  const run = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;

  async function user(invited = false): Promise<{ id: number; email: string }> {
    const email = `dev-${run}-${users.length}@example.com`;
    const { rows } = await sql.query("insert into users (name, email) values ($1, $2) returning id", ["Dev", email]);
    users.push(rows[0].id);
    emails.push(email);
    if (invited) await sql.query("insert into invites (email) values ($1)", [email]);
    return { id: rows[0].id, email };
  }

  const closed = {}; // an environment without PAPYRUS_API_OPEN

  beforeAll(async () => {
    const started = await startDbProxy();
    proxy = started.server;
    vi.stubEnv("DATABASE_URL", DATABASE_URL!);
    vi.stubEnv("PAPYRUS_DB_WS_PROXY", `127.0.0.1:${started.port}`);
    dev = await import("./dev");
    sql = (await import("./db")).sql;
  });

  afterAll(async () => {
    if (sql) {
      await sql.query("delete from access_requests where email = any($1)", [emails]);
      await sql.query("delete from invites where email = any($1)", [emails]);
      await sql.query("delete from users where id = any($1)", [users]);
      await sql.end();
    }
    proxy?.close();
    vi.unstubAllEnvs();
  });

  describe("createKey", () => {
    it("refuses an account whose email isn't invited", async () => {
      const { id, email } = await user();
      expect(await dev.createKey(id, "laptop", email, closed)).toEqual({ error: "not_invited" });
      expect(await dev.listKeys(id)).toEqual([]);
    });

    it("refuses a session with no verified email", async () => {
      const { id } = await user(true);
      expect(await dev.createKey(id, "laptop", null, closed)).toEqual({ error: "not_invited" });
    });

    it("skips the invite check when PAPYRUS_API_OPEN is 1", async () => {
      const { id, email } = await user();
      const made = await dev.createKey(id, "laptop", email, { PAPYRUS_API_OPEN: "1" });
      expect("key" in made && made.key).toMatch(KEY_PATTERN);
    });

    it("matches the invite on the lower-cased email", async () => {
      const { id, email } = await user(true);
      const made = await dev.createKey(id, "laptop", email.toUpperCase(), closed);
      expect("key" in made).toBe(true);
    });

    it("stores the key's hash and prefix, and the key itself nowhere", async () => {
      const { id, email } = await user(true);
      const made = await dev.createKey(id, "  laptop  ", email, closed);
      if (!("key" in made)) throw new Error(`no key: ${made.error}`);
      expect(made.key).toMatch(KEY_PATTERN);

      const { rows } = await sql.query("select name, prefix, key_hash, revoked_at from api_keys where user_id = $1", [id]);
      expect(rows).toEqual([{ name: "laptop", prefix: displayPrefix(made.key), key_hash: await hashKey(made.key), revoked_at: null }]);

      // Every row of every table: the plaintext key appears in none of them.
      const tables = await sql.query("select tablename from pg_tables where schemaname = 'public'");
      for (const { tablename } of tables.rows) {
        const dump = await sql.query(`select * from "${tablename}"`);
        expect(JSON.stringify(dump.rows), tablename).not.toContain(made.key);
        expect(JSON.stringify(dump.rows), tablename).not.toContain(made.key.slice(13));
      }
    });

    it("needs a name", async () => {
      const { id, email } = await user(true);
      expect(await dev.createKey(id, "   ", email, closed)).toEqual({ error: "name_required" });
    });

    it("refuses a name over 60 characters, counting code points, instead of cutting it", async () => {
      const { id, email } = await user(true);
      expect(await dev.createKey(id, "x".repeat(61), email, closed)).toEqual({ error: "name_too_long" });
      // 60 emoji are 120 UTF-16 units but 60 characters: accepted, and never split mid-pair.
      const sixty = "\u{1F511}".repeat(60);
      expect("key" in (await dev.createKey(id, sixty, email, closed))).toBe(true);
      expect((await dev.listKeys(id))[0].name).toBe(sixty);
      expect(await dev.createKey(id, "\u{1F511}".repeat(61), email, closed)).toEqual({ error: "name_too_long" });
    });

    it("refuses control characters, line breaks and bidi overrides in a name", async () => {
      const { id, email } = await user(true);
      for (const name of ["lap\ntop", "lap\ttop", "lap\u0000top", "lap\u007ftop", "evil\u202Egnp.exe", "lap\u2066top", "lap\u200Btop", "lap\u2028top"]) {
        expect(await dev.createKey(id, name, email, closed), JSON.stringify(name)).toEqual({ error: "name_invalid" });
      }
      expect(await dev.listKeys(id)).toEqual([]);
      expect("key" in (await dev.createKey(id, "Ada's laptop — staging (2)", email, closed))).toBe(true);
    });

    it("allows five active keys, refuses a sixth, and allows one again after a revoke", async () => {
      const { id, email } = await user(true);
      for (let i = 1; i <= 5; i++) expect("key" in (await dev.createKey(id, `key ${i}`, email, closed))).toBe(true);
      expect(await dev.createKey(id, "key 6", email, closed)).toEqual({ error: "too_many_keys" });

      const [first] = await dev.listKeys(id);
      expect(await dev.revokeKey(id, first.id)).toBe(true);
      expect("key" in (await dev.createKey(id, "key 6", email, closed))).toBe(true);
    });

    it("holds the five-key limit when keys are created at once", async () => {
      const { id, email } = await user(true);
      const made = await Promise.all(Array.from({ length: 8 }, (_, i) => dev.createKey(id, `key ${i}`, email, closed)));
      expect(made.filter((m) => "key" in m)).toHaveLength(5);
      expect((await dev.listKeys(id)).length).toBe(5);
    });

    it("sends api_key_created from the action, never from here", async () => {
      const { readFileSync } = await import("node:fs");
      expect(readFileSync(new URL("./dev.ts", import.meta.url), "utf8")).not.toContain("track");
    });
  });

  describe("an account that no longer exists", () => {
    it("is reported by accountExists", async () => {
      const { id } = await user();
      expect(await dev.accountExists(id)).toBe(true);
      await dev.deleteAccount(id, null);
      expect(await dev.accountExists(id)).toBe(false);
    });

    it("can't create a key, revoke one or request access, and nothing throws", async () => {
      const { id, email } = await user(true);
      await dev.createKey(id, "laptop", email, closed);
      const [key] = await dev.listKeys(id);
      await sql.query("delete from users where id = $1", [id]); // as another device deleting it would
      expect(await dev.createKey(id, "again", email, closed)).toEqual({ error: "no_account" });
      expect(await dev.createKey(id, "again", email, { PAPYRUS_API_OPEN: "1" })).toEqual({ error: "no_account" });
      expect(await dev.revokeKey(id, key.id)).toBe(false);
      expect(await dev.requestAccess(id, email, 100, "")).toEqual({ error: "no_account" });
      const { rows } = await sql.query("select count(*)::int as n from access_requests where email = $1", [email]);
      expect(rows[0].n).toBe(0);
    });
  });

  describe("listKeys and revokeKey", () => {
    it("lists active keys, newest first, without their hashes", async () => {
      const { id, email } = await user(true);
      await dev.createKey(id, "first", email, closed);
      await dev.createKey(id, "second", email, closed);
      const keys = await dev.listKeys(id);
      expect(keys.map((k) => k.name)).toEqual(["second", "first"]);
      expect(Object.keys(keys[0]).sort()).toEqual(["createdAt", "id", "lastUsedAt", "name", "prefix"]);
      expect(keys[0].lastUsedAt).toBe(null);
      expect(Date.parse(keys[0].createdAt)).not.toBeNaN();
    });

    it("revoking another account's key changes nothing", async () => {
      const owner = await user(true);
      const other = await user(true);
      await dev.createKey(owner.id, "owner's", owner.email, closed);
      const [key] = await dev.listKeys(owner.id);
      expect(await dev.revokeKey(other.id, key.id)).toBe(false);
      const { rows } = await sql.query("select revoked_at from api_keys where id = $1", [key.id]);
      expect(rows[0].revoked_at).toBe(null);
      expect(await dev.listKeys(owner.id)).toHaveLength(1);
    });

    it("revokes once, hides the key, and treats a malformed id as no key", async () => {
      const { id, email } = await user(true);
      await dev.createKey(id, "laptop", email, closed);
      const [key] = await dev.listKeys(id);
      expect(await dev.revokeKey(id, key.id)).toBe(true);
      expect(await dev.revokeKey(id, key.id)).toBe(false);
      expect(await dev.listKeys(id)).toEqual([]);
      expect(await dev.revokeKey(id, "not-a-uuid'; drop table users; --")).toBe(false);
    });
  });

  describe("usageThisMonth", () => {
    it("reads this month's pages, and on 2026-12-31 resets on 2027-01-01", async () => {
      const { id } = await user();
      await sql.query("insert into usage_periods (user_id, period_start, period_end, pages, requests) values ($1, '2026-12-01', '2027-01-01', 412, 30)", [id]);
      await sql.query("insert into usage_periods (user_id, period_start, period_end, pages, requests) values ($1, '2026-11-01', '2026-12-01', 999, 80)", [id]);
      expect(await dev.usageThisMonth(id, new Date("2026-12-31T23:59:59Z"))).toEqual({ used: 412, allowance: 1000, resetsOn: "2027-01-01" });
    });

    it("is zero in a month with no usage, resetting on the 1st of the next month (UTC)", async () => {
      const { id } = await user();
      expect(await dev.usageThisMonth(id, new Date("2027-02-14T12:00:00Z"))).toEqual({ used: 0, allowance: 1000, resetsOn: "2027-03-01" });
      expect((await dev.usageThisMonth(id, new Date("2027-01-31T23:30:00-05:00"))).resetsOn).toBe("2027-03-01");
    });
  });

  describe("recentCalls", () => {
    it("lists the account's last calls, newest first, numbers and codes only", async () => {
      const me = await user();
      const other = await user();
      for (let i = 0; i < 25; i++) {
        await sql.query(
          "insert into usage_events (user_id, at, endpoint, format, bytes, pages, duration_ms, status) values ($1, now() - make_interval(mins => $2), '/v1/convert', 'pdf', 1000, 2, 340, 200)",
          [me.id, i],
        );
      }
      await sql.query("insert into usage_events (user_id, endpoint, status) values ($1, '/v1/chunk', 200)", [other.id]);

      const calls = await dev.recentCalls(me.id);
      expect(calls).toHaveLength(20);
      expect(calls[0]).toEqual({ at: expect.any(String), endpoint: "/v1/convert", format: "pdf", pages: 2, status: 200, durationMs: 340 });
      expect(Date.parse(calls[0].at)).toBeGreaterThan(Date.parse(calls[1].at));
      expect(calls.every((c) => c.endpoint === "/v1/convert")).toBe(true);
      expect(await dev.recentCalls(me.id, 3)).toHaveLength(3);
    });
  });

  describe("requestAccess", () => {
    it("records the request", async () => {
      const { id, email } = await user();
      expect(await dev.latestAccessRequest(id)).toBe(null);
      expect(await dev.requestAccess(id, email, 5000, "RAG over our wiki")).toEqual({ ok: true });
      const { rows } = await sql.query("select email, monthly_pages, note from access_requests where user_id = $1", [id]);
      expect(rows).toEqual([{ email, monthly_pages: 5000, note: "RAG over our wiki" }]);
      expect(Date.parse((await dev.latestAccessRequest(id))!)).not.toBeNaN();
    });

    it("takes one request a day per account, and says so", async () => {
      const { id, email } = await user();
      expect(await dev.requestAccess(id, email, 1000, "first")).toEqual({ ok: true });
      expect(await dev.requestAccess(id, email, 2000, "second")).toEqual({ error: "already_requested" });
      // A day later another is taken.
      await sql.query("update access_requests set created_at = now() - interval '25 hours' where user_id = $1", [id]);
      expect(await dev.requestAccess(id, email, 2000, "next day")).toEqual({ ok: true });
      const { rows } = await sql.query("select note from access_requests where user_id = $1 order by created_at", [id]);
      expect(rows.map((r) => r.note)).toEqual(["first", "next day"]);
    });

    it("holds one a day when requests arrive at once", async () => {
      const { id, email } = await user();
      const results = await Promise.all(Array.from({ length: 6 }, (_, i) => dev.requestAccess(id, email, 100, `try ${i}`)));
      expect(results.filter((r) => "ok" in r)).toHaveLength(1);
      expect(results.filter((r) => "error" in r && r.error === "already_requested")).toHaveLength(5);
      const { rows } = await sql.query("select count(*)::int as n from access_requests where user_id = $1", [id]);
      expect(rows[0].n).toBe(1);
    });

    it("checks what it is given", async () => {
      const { id, email } = await user();
      expect(await dev.requestAccess(id, "not an email", 5000, "")).toEqual({ error: "email_invalid" });
      expect(await dev.requestAccess(id, email, -1, "")).toEqual({ error: "pages_invalid" });
      expect(await dev.requestAccess(id, email, 1.5, "")).toEqual({ error: "pages_invalid" });
      expect(await dev.requestAccess(id, email, 5000, "x".repeat(2001))).toEqual({ error: "note_too_long" });
      expect(await dev.requestAccess(id, email, null, "")).toEqual({ ok: true });
    });
  });

  describe("deleteAccount", () => {
    it("removes the account with its keys, usage, events, GitHub link, access requests and invite", async () => {
      const { id, email } = await user(true);
      await dev.createKey(id, "laptop", email, closed);
      await sql.query("insert into usage_periods (user_id, period_start, period_end) values ($1, '2026-12-01', '2027-01-01')", [id]);
      await sql.query("insert into usage_events (user_id, endpoint, status) values ($1, '/v1/convert', 200)", [id]);
      await sql.query(`insert into accounts ("userId", type, provider, "providerAccountId") values ($1, 'oauth', 'github', $2)`, [id, `gh-${run}`]);
      await dev.requestAccess(id, email, 2000, "");
      const other = await user(true);
      await dev.createKey(other.id, "theirs", other.email, closed);

      await dev.deleteAccount(id, email.toUpperCase());

      for (const [table, column] of [
        ["users", "id"],
        ["api_keys", "user_id"],
        ["usage_periods", "user_id"],
        ["usage_events", "user_id"],
        ["accounts", '"userId"'],
        ["access_requests", "user_id"],
      ]) {
        const { rows } = await sql.query(`select count(*)::int as n from ${table} where ${column} = $1`, [id]);
        expect(rows[0].n, table).toBe(0);
      }
      const { rows } = await sql.query("select count(*)::int as n from access_requests where email = $1", [email]);
      expect(rows[0].n).toBe(0);
      const invites = await sql.query("select email from invites where email = any($1)", [[email, other.email]]);
      expect(invites.rows).toEqual([{ email: other.email }]);
      expect(await dev.listKeys(other.id)).toHaveLength(1);
    });

    it("removes an invite made for the reply-to email of an access request", async () => {
      const { id, email } = await user();
      const replyTo = `reply-${run}@example.com`;
      emails.push(replyTo);
      expect(await dev.requestAccess(id, replyTo.toUpperCase(), null, "")).toEqual({ ok: true });
      // The founder invited the address typed into the form, not the GitHub one.
      await sql.query("insert into invites (email) values ($1)", [replyTo]);

      await dev.deleteAccount(id, email);

      const { rows } = await sql.query("select count(*)::int as n from invites where email = $1", [replyTo]);
      expect(rows[0].n).toBe(0);
      const requests = await sql.query("select count(*)::int as n from access_requests where email = $1", [replyTo]);
      expect(requests.rows[0].n).toBe(0);
    });

    it("keeps another account's invite when a request merely typed its email", async () => {
      const victim = await user(true);
      const { id, email } = await user();
      // A asks for access with B's email as the reply-to, then deletes their account.
      expect(await dev.requestAccess(id, victim.email.toUpperCase(), null, "")).toEqual({ ok: true });

      await dev.deleteAccount(id, email);

      const { rows } = await sql.query("select count(*)::int as n from invites where email = $1", [victim.email]);
      expect(rows[0].n).toBe(1);
      expect(await dev.isInvited(victim.email, closed)).toBe(true);
    });

    it("keeps an invite for an email another account's own access request gave", async () => {
      const other = await user();
      const replyTo = `shared-${run}@example.com`;
      emails.push(replyTo);
      expect(await dev.requestAccess(other.id, replyTo, null, "")).toEqual({ ok: true });
      await sql.query("insert into invites (email) values ($1)", [replyTo]);
      const { id, email } = await user();
      expect(await dev.requestAccess(id, replyTo, null, "")).toEqual({ ok: true });

      await dev.deleteAccount(id, email);

      const { rows } = await sql.query("select count(*)::int as n from invites where email = $1", [replyTo]);
      expect(rows[0].n).toBe(1);
    });

    it("removes the invite for the stored email too, when the session has none", async () => {
      const { id, email } = await user(true);
      await dev.deleteAccount(id, null);
      const { rows } = await sql.query("select count(*)::int as n from invites where email = $1", [email]);
      expect(rows[0].n).toBe(0);
    });
  });
});
