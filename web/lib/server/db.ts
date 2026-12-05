import "server-only";
import { Pool, neonConfig } from "@neondatabase/serverless";

/**
 * Papyrus Dev's database: one Neon pool per server process, opened on the
 * first query. Importing this module never reads DATABASE_URL, so pages
 * that import it still build and render where no database is configured;
 * the first query there throws an error that names the variable (and
 * never prints its value).
 */
let pool: Pool | undefined;

const LOOPBACK = /^(?:127\.0\.0\.1|localhost|\[::1\]):\d+$/;

/**
 * Tests only. PAPYRUS_DB_WS_PROXY (`127.0.0.1:<port>`) routes the driver
 * through e2e/fixtures/db-proxy.ts to a plain local Postgres, the way
 * Neon's own WebSocket endpoint would. Production never sets it and talks
 * to Neon directly. Only a loopback address is accepted, so a stray value
 * can never send database traffic unencrypted across a network.
 */
export function routeThroughLocalProxy(env: Record<string, string | undefined> = process.env): boolean {
  const proxy = env.PAPYRUS_DB_WS_PROXY?.trim();
  if (!proxy) return false;
  if (!LOOPBACK.test(proxy)) throw new Error("PAPYRUS_DB_WS_PROXY must be a loopback address (127.0.0.1:<port>).");
  neonConfig.wsProxy = (host, port) => `${proxy}/v2?address=${host}:${port}`;
  neonConfig.useSecureWebSocket = false;
  neonConfig.pipelineTLS = false;
  neonConfig.pipelineConnect = false;
  return true;
}

function open(): Pool {
  if (pool) return pool;
  const connectionString = process.env.DATABASE_URL?.trim();
  if (!connectionString) {
    throw new Error("DATABASE_URL is not set: Papyrus Dev's database is not configured on this server.");
  }
  routeThroughLocalProxy();
  pool = new Pool({ connectionString });
  return pool;
}

/** The Neon pool (`sql.query(text, params)`). Server code only. */
export const sql: Pool = new Proxy({} as Pool, {
  get(_target, property) {
    const target = open();
    const value = Reflect.get(target, property, target);
    return typeof value === "function" ? value.bind(target) : value;
  },
});
