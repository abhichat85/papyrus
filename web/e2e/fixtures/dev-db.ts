import { Pool, neonConfig } from "@neondatabase/serverless";
import { encode } from "next-auth/jwt";
import { DASHBOARD_DB, DB_PROXY_PORT, E2E_AUTH_SECRET } from "./dashboard-env";

/**
 * The dashboard e2e's database and session: the same Neon driver the site
 * uses, through the test proxy, and a session cookie made with Auth.js's
 * own `encode` and the test server's secret. The app has no bypass: the
 * cookie is exactly what Auth.js sets after a GitHub sign-in.
 */
export function testPool(): Pool {
  neonConfig.wsProxy = (host, port) => `127.0.0.1:${DB_PROXY_PORT}/v2?address=${host}:${port}`;
  neonConfig.useSecureWebSocket = false;
  neonConfig.pipelineTLS = false;
  neonConfig.pipelineConnect = false;
  return new Pool({ connectionString: DASHBOARD_DB });
}

/** Auth.js's session cookie on plain http (no __Secure- prefix), for the given account. */
export async function sessionCookie(userId: number, email: string | null, baseURL: string) {
  const name = "authjs.session-token";
  const value = await encode({ token: { sub: String(userId), email, name: "E2E Dev" }, secret: E2E_AUTH_SECRET, salt: name });
  return { name, value, url: baseURL, httpOnly: true, sameSite: "Lax" as const };
}
