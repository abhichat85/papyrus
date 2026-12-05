import { expect, test } from "@playwright/test";
import { seriousViolations } from "./fixtures/axe";

// The e2e server runs without AUTH_SECRET, DATABASE_URL or a GitHub app,
// as local dev and CI do: sign-in must say so, never crash.

test.describe("/signin, not configured", () => {
  test("answers 200 with the not-configured note instead of the button", async ({ page }) => {
    const response = await page.goto("/signin");
    expect(response?.status()).toBe(200);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Sign in to Papyrus Dev");
    await expect(page.getByText("Sign-in isn't configured here")).toBeVisible();
    await expect(page.getByRole("button", { name: "Continue with GitHub" })).toHaveCount(0);
  });

  test("says Papyrus Dev is a private beta and that signing in requests access", async ({ page }) => {
    await page.goto("/signin");
    const main = page.getByRole("main");
    await expect(main).toContainText("private beta");
    await expect(main).toContainText("request access");
    await expect(main.getByRole("link", { name: "Terms" })).toHaveAttribute("href", "/terms");
    await expect(main.getByRole("link", { name: "Privacy" })).toHaveAttribute("href", "/privacy");
  });

  test("shows no API address", async ({ page }) => {
    await page.goto("/signin");
    await expect(page.getByRole("main")).not.toContainText(/https?:\/\/|run\.app/);
  });

  test("has no serious or critical axe violations", async ({ page }) => {
    await page.goto("/signin");
    expect(await seriousViolations(page)).toEqual([]);
  });

  test("is kept out of search", async ({ page }) => {
    await page.goto("/signin");
    await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
  });
});

test.describe("at 375 px", () => {
  test.use({ viewport: { width: 375, height: 812 } });
  test("/signin has no horizontal scroll", async ({ page }) => {
    await page.goto("/signin");
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  });
});

test("/dashboard sends a visitor with no session to /signin", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/signin$/);
  await expect(page.getByText("Sign-in isn't configured here")).toBeVisible();
});

test("the auth routes answer 404 while sign-in is off", async ({ request }) => {
  const response = await request.get("/api/auth/providers");
  expect(response.status()).toBe(404);
});

test("the nav's Sign in goes to /dashboard", async ({ page, isMobile }) => {
  test.skip(isMobile, "the phone nav keeps only the wordmark, the menus and Convert");
  await page.goto("/");
  await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Sign in", exact: true })).toHaveAttribute("href", "/dashboard");
});

test("phones reach Sign in through the Products menu's Papyrus Dev column", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Main" });
  await expect(nav.getByRole("link", { name: "Sign in", exact: true })).toBeHidden();
  await nav.getByText("Products").click();
  await expect(nav.getByRole("link", { name: "Sign in or request access" })).toHaveAttribute("href", "/dashboard");
});

test("/dev's Request beta access leads to sign-in, not a GitHub issue", async ({ page }) => {
  await page.goto("/dev");
  await expect(page.getByRole("link", { name: "Request beta access" })).toHaveAttribute("href", "/dashboard");
});

test("neither page is in the sitemap, and robots keeps crawlers out of /dashboard", async ({ request }) => {
  const sitemap = await (await request.get("/sitemap.xml")).text();
  expect(sitemap).toContain("<loc>");
  expect(sitemap).not.toMatch(/\/(signin|dashboard)</);
  const robots = await (await request.get("/robots.txt")).text();
  expect(robots).toMatch(/^Disallow: \/dashboard$/m);
});
