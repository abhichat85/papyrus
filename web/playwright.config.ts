import { defineConfig, devices } from "@playwright/test";

// 3473 is `npm run dev`; 3492 keeps the e2e server out of its way.
const PORT = Number(process.env.E2E_PORT ?? 3492);
const BASE_URL = `http://127.0.0.1:${PORT}`;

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
  webServer: {
    // The production build, as deployed. /api/convert is mocked in the
    // tests, so no engine runs; PAPYRUS_API_URL points at a closed port so
    // anything that does reach for it fails fast.
    command: `npx next build && npx next start -p ${PORT}`,
    url: BASE_URL,
    reuseExistingServer: !process.env.CI,
    timeout: 240_000,
    env: { PAPYRUS_API_URL: "http://127.0.0.1:9" },
  },
});
