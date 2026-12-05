import "server-only";
import { displayPrefix, hashKey, newKey } from "@/lib/keys";
import { sql } from "@/lib/server/db";

/**
 * Papyrus Dev's account data for the dashboard: usage, keys, recent calls,
 * access requests and account deletion. Every function takes the signed-in
 * account's id and touches only that account's rows; the dashboard's
 * actions pass the id from the session, never from the form.
 *
 * A key's plaintext exists only in `createKey`'s return value, shown once.
 * The database gets its sha256 hash and its display prefix.
 */

type Env = Record<string, string | undefined>;

/** The Free plan, the only plan in 1.0. */
export const ALLOWANCE = 1000;
export const MAX_ACTIVE_KEYS = 5;
export const MAX_NAME_LENGTH = 60;
export const MAX_NOTE_LENGTH = 2000;

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const iso = (value: unknown): string => (value instanceof Date ? value : new Date(String(value))).toISOString();
const isoOrNull = (value: unknown): string | null => (value == null ? null : iso(value));
const day = (date: Date) => date.toISOString().slice(0, 10);

export type Usage = { used: number; allowance: typeof ALLOWANCE; resetsOn: string };

/** Pages billed this calendar month (UTC), and the date the allowance resets: the 1st of next month. */
export async function usageThisMonth(userId: number, now: Date = new Date()): Promise<Usage> {
  const start = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 1));
  const next = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1));
  const { rows } = await sql.query("select pages from usage_periods where user_id = $1 and period_start = $2::date", [userId, day(start)]);
  return { used: Number(rows[0]?.pages ?? 0), allowance: ALLOWANCE, resetsOn: day(next) };
}

/**
 * Whether this verified email may create keys: it is in `invites`, or the
 * beta is open (PAPYRUS_API_OPEN=1). No verified email, no keys.
 */
export async function isInvited(email: string | null, env: Env = process.env): Promise<boolean> {
  if (env.PAPYRUS_API_OPEN === "1") return true;
  if (!email) return false;
  const { rows } = await sql.query("select 1 from invites where email = $1", [email.trim().toLowerCase()]);
  return rows.length > 0;
}

export type KeyRow = { id: string; name: string; prefix: string; createdAt: string; lastUsedAt: string | null };

/** The account's active keys, newest first. Never their hashes. */
export async function listKeys(userId: number): Promise<KeyRow[]> {
  const { rows } = await sql.query(
    "select id, name, prefix, created_at, last_used_at from api_keys where user_id = $1 and revoked_at is null order by created_at desc, id",
    [userId],
  );
  return rows.map((row) => ({
    id: String(row.id),
    name: String(row.name),
    prefix: String(row.prefix),
    createdAt: iso(row.created_at),
    lastUsedAt: isoOrNull(row.last_used_at),
  }));
}

export type CreateKeyResult = { key: string } | { error: "not_invited" | "too_many_keys" | "name_required" };

/**
 * A new key for the account, returned once. `email` is the session's
 * verified primary email (the invite is matched on it, lower-cased).
 * The five-key limit holds under concurrent requests: the account's row is
 * locked while its keys are counted.
 */
export async function createKey(userId: number, name: string, email: string | null, env: Env = process.env): Promise<CreateKeyResult> {
  const label = name.trim().slice(0, MAX_NAME_LENGTH);
  if (!label) return { error: "name_required" };
  if (!(await isInvited(email, env))) return { error: "not_invited" };

  const key = newKey();
  const client = await sql.connect();
  try {
    await client.query("begin");
    const owner = await client.query("select id from users where id = $1 for update", [userId]);
    if (owner.rows.length === 0) {
      await client.query("rollback");
      return { error: "not_invited" };
    }
    const active = await client.query("select count(*)::int as n from api_keys where user_id = $1 and revoked_at is null", [userId]);
    if (active.rows[0].n >= MAX_ACTIVE_KEYS) {
      await client.query("rollback");
      return { error: "too_many_keys" };
    }
    await client.query("insert into api_keys (user_id, name, prefix, key_hash) values ($1, $2, $3, $4)", [
      userId,
      label,
      displayPrefix(key),
      await hashKey(key),
    ]);
    await client.query("commit");
    return { key };
  } catch (error) {
    await client.query("rollback").catch(() => {});
    throw error;
  } finally {
    client.release();
  }
}

/** Revokes one of the account's own active keys. False when the id isn't one (another account's, revoked, or malformed). */
export async function revokeKey(userId: number, keyId: string): Promise<boolean> {
  if (!UUID.test(keyId)) return false;
  const { rowCount } = await sql.query("update api_keys set revoked_at = now() where id = $1 and user_id = $2 and revoked_at is null", [
    keyId,
    userId,
  ]);
  return (rowCount ?? 0) > 0;
}

export type Call = { at: string; endpoint: string | null; format: string | null; pages: number | null; status: number | null; durationMs: number | null };

/** The account's last calls, newest first: numbers and codes only (no file names exist to show). */
export async function recentCalls(userId: number, limit = 20): Promise<Call[]> {
  const { rows } = await sql.query(
    "select at, endpoint, format, pages, status, duration_ms from usage_events where user_id = $1 order by at desc, id desc limit $2",
    [userId, Math.max(1, Math.min(100, Math.floor(limit)))],
  );
  return rows.map((row) => ({
    at: iso(row.at),
    endpoint: row.endpoint ?? null,
    format: row.format ?? null,
    pages: row.pages ?? null,
    status: row.status ?? null,
    durationMs: row.duration_ms ?? null,
  }));
}

export type AccessRequestResult = { ok: true } | { error: "email_invalid" | "pages_invalid" | "note_too_long" };

/** Records a request for access or for more pages. Nothing is sent anywhere; the founder reads the table. */
export async function requestAccess(userId: number, email: string, monthlyPages: number | null, note: string): Promise<AccessRequestResult> {
  const address = email.trim().toLowerCase();
  if (!EMAIL.test(address) || address.length > 255) return { error: "email_invalid" };
  if (monthlyPages !== null && (!Number.isSafeInteger(monthlyPages) || monthlyPages < 1 || monthlyPages > 100_000_000)) {
    return { error: "pages_invalid" };
  }
  const text = note.trim();
  if (text.length > MAX_NOTE_LENGTH) return { error: "note_too_long" };
  await sql.query("insert into access_requests (user_id, email, monthly_pages, note) values ($1, $2, $3, $4)", [
    userId,
    address,
    monthlyPages,
    text || null,
  ]);
  return { ok: true };
}

/** When the account last asked for access or more pages, or null. */
export async function latestAccessRequest(userId: number): Promise<string | null> {
  const { rows } = await sql.query("select max(created_at) as at from access_requests where user_id = $1", [userId]);
  return isoOrNull(rows[0]?.at);
}

/**
 * Deletes the account: its keys, usage periods, usage events and GitHub
 * link go with the user row (foreign keys cascade), and its access requests
 * are deleted rather than kept without an owner.
 */
export async function deleteAccount(userId: number): Promise<void> {
  const client = await sql.connect();
  try {
    await client.query("begin");
    await client.query("delete from access_requests where user_id = $1", [userId]);
    await client.query("delete from users where id = $1", [userId]);
    await client.query("commit");
  } catch (error) {
    await client.query("rollback").catch(() => {});
    throw error;
  } finally {
    client.release();
  }
}
