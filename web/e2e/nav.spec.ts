import { expect, test } from "@playwright/test";

// The nav's signed-in label. The nav is static; a plain hint cookie
// (pd_hint=1, see lib/account-hint.ts) swaps "Sign in" for "Dashboard" after
// the page mounts. No database or sign-in is needed: the hint grants nothing.

test("shows Sign in with no hint", async ({ page, isMobile }) => {
  await page.goto("/pricing");
  const nav = page.getByRole("navigation", { name: "Main" });
  if (!isMobile) await expect(nav.getByRole("link", { name: "Sign in", exact: true })).toHaveAttribute("href", "/dashboard");
  await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveCount(0);
});

test("the static HTML says Sign in even to a visitor with the hint, then it swaps to Dashboard", async ({ page, request, baseURL, isMobile }) => {
  const html = await (await request.get("/pricing", { headers: { cookie: "pd_hint=1" } })).text();
  expect(html).toContain(">Sign in<");
  await page.context().addCookies([{ name: "pd_hint", value: "1", url: baseURL! }]);
  await page.goto("/pricing");
  const nav = page.getByRole("navigation", { name: "Main" });
  if (!isMobile) {
    await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveAttribute("href", "/dashboard");
    await expect(nav.getByRole("link", { name: "Sign in", exact: true })).toHaveCount(0);
  }
});

test("phones reach the dashboard through the Products menu with the hint", async ({ page, baseURL, isMobile }) => {
  test.skip(!isMobile, "the Products menu is the phone route");
  await page.context().addCookies([{ name: "pd_hint", value: "1", url: baseURL! }]);
  await page.goto("/pricing");
  const nav = page.getByRole("navigation", { name: "Main" });
  await nav.getByText("Products").click();
  await expect(nav.getByRole("link", { name: "Dashboard", exact: true })).toHaveAttribute("href", "/dashboard");
  await expect(nav.getByRole("link", { name: "Sign in or request access" })).toHaveCount(0);
});
