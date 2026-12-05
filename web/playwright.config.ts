import { defineConfig, devices } from "@playwright/test";
import { DASHBOARD_DB, DASHBOARD_PORT, DB_PROXY_PORT, E2E_AUTH_SECRET } from "./e2e/fixtures/dashboard-env";

// 3473 is `npm run dev`; 3492 keeps the e2e server out of its way.
const PORT = Number(process.env.E2E_PORT ?? 3492);
const BASE_URL = `http://127.0.0.1:${PORT}`;

// A second server has sign-in configured, beside the first that has none.
// The nav spec (e2e/nav.spec.ts) runs on it always; the dashboard e2e
// (e2e/dashboard.spec.ts) also needs PAPYRUS_WEB_TEST_DATABASE_URL to name a
// migrated Postgres (CI's `hosted` job). e2e/fixtures/dashboard-env.ts holds
// its settings.

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    // The CI stand-in for mobile Safari.
    { name: "webkit-iphone", use: { ...devices["iPhone 13"] } },
  ],
  webServer: [
    {
      // The production build, as deployed. /api/convert is mocked in the
      // tests, so no engine runs; PAPYRUS_API_URL points at a closed port so
      // anything that does reach for it fails fast.
      command: `npx next build && npx next start -p ${PORT}`,
      url: BASE_URL,
      reuseExistingServer: !process.env.CI,
      timeout: 240_000,
      env: { PAPYRUS_API_URL: "http://127.0.0.1:9" },
    },
    // Started after the build above (Playwright starts web servers in order).
    // Sign-in is configured here so the nav's signed-in state can be tested:
    // that needs only AUTH_SECRET and a DATABASE_URL, since a session is a
    // signed cookie. Without a real database the URL is a placeholder that
    // nothing reads; the dashboard suite needs the real one and the proxy.
    ...(DASHBOARD_DB
      ? [
          {
            command: `node --experimental-strip-types e2e/fixtures/db-proxy.ts ${DB_PROXY_PORT}`,
            url: `http://127.0.0.1:${DB_PROXY_PORT}/`,
            reuseExistingServer: false,
            timeout: 30_000,
          },
        ]
      : []),
    {
      command: `npx next start -p ${DASHBOARD_PORT}`,
      url: `http://127.0.0.1:${DASHBOARD_PORT}/`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        PAPYRUS_API_URL: "http://127.0.0.1:9",
        DATABASE_URL: DASHBOARD_DB ?? "postgres://placeholder:placeholder@127.0.0.1:9/placeholder",
        ...(DASHBOARD_DB ? { PAPYRUS_DB_WS_PROXY: `127.0.0.1:${DB_PROXY_PORT}` } : {}),
        // A secret for this test server only; the specs sign their session cookies with it.
        AUTH_SECRET: E2E_AUTH_SECRET,
        AUTH_TRUST_HOST: "true",
      },
    },
  ],
});
