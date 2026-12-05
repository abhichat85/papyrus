import { expect, test } from "@playwright/test";
import { DASHBOARD_PORT } from "./fixtures/dashboard-env";
import { sessionCookie } from "./fixtures/dev-db";

// The nav's signed-in state, on the second test server (sign-in configured).
// currentSession() only decodes the signed JWT cookie, so this needs no
// database: the server's DATABASE_URL is a placeholder when the dashboard
// suite's real one is not set, and nothing here reads it.

const BASE = `http://127.0.0.1:${DASHBOARD_PORT}`;

test.describe("the nav, with sign-in configured", () => {
  test.use({ baseURL: BASE });

  test("offers Sign in to a visitor with no session", async ({ page, isMobile }) => {
    await page.goto("/pricing");
    const nav = page.getByRole("navigation", { name: "Main" });
    if (!isMobile) await expect(nav.getByRole("link", { name: "Sign in", exact: true })).toHaveAttribute("href", "/dashboard");
    await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveCount(0);
  });

  test("shows Dashboard instead of Sign in with a session, in the first HTML", async ({ page, request, isMobile }) => {
    const cookie = await sessionCookie(1, "someone@example.com", BASE);
    // Server-rendered: the markup itself has the link, so no flash of "Sign in".
    const html = await (await request.get("/pricing", { headers: { cookie: `${cookie.name}=${cookie.value}` } })).text();
    expect(html).toContain(">Dashboard<");
    expect(html).not.toContain(">Sign in<");

    await page.context().addCookies([cookie]);
    await page.goto("/pricing");
    const nav = page.getByRole("navigation", { name: "Main" });
    if (!isMobile) await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveAttribute("href", "/dashboard");
    await expect(nav.getByRole("link", { name: "Sign in", exact: true })).toHaveCount(0);
  });

  test("phones reach the dashboard through the Products menu once signed in", async ({ page, isMobile }) => {
    test.skip(!isMobile, "the Products menu is the phone route");
    await page.context().addCookies([await sessionCookie(1, "someone@example.com", BASE)]);
    await page.goto("/pricing");
    const nav = page.getByRole("navigation", { name: "Main" });
    await nav.getByText("Products").click();
    await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveAttribute("href", "/dashboard");
    await expect(nav.getByRole("link", { name: "Sign in or request access" })).toHaveCount(0);
  });
});
