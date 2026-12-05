import "server-only";
import { Pool } from "@neondatabase/serverless";

/**
 * Papyrus Dev's database: one Neon pool per server process, opened on the
 * first query. Importing this module never reads DATABASE_URL, so pages
 * that import it still build and render where no database is configured;
 * the first query there throws an error that names the variable (and
 * never prints its value).
 */
let pool: Pool | undefined;

function open(): Pool {
  if (pool) return pool;
  const connectionString = process.env.DATABASE_URL?.trim();
  if (!connectionString) {
    throw new Error("DATABASE_URL is not set: Papyrus Dev's database is not configured on this server.");
  }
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
