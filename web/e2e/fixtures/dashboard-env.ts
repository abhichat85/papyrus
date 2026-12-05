/**
 * The dashboard e2e's settings, shared by playwright.config.ts and the
 * spec. The secret signs session cookies for the test server only; it is
 * not, and must never become, a deployed AUTH_SECRET.
 */
const PORT = Number(process.env.E2E_PORT ?? 3492);

export const DASHBOARD_DB = process.env.PAPYRUS_WEB_TEST_DATABASE_URL?.trim() || undefined;
export const DASHBOARD_PORT = PORT + 1;
export const DB_PROXY_PORT = PORT + 2;
export const E2E_AUTH_SECRET = "papyrus-e2e-only-session-secret-never-deployed";
