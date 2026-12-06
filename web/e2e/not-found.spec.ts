import { expect, test } from "@playwright/test";

// An unknown page, a scanner's path (never fetched as a link) and a share
// link that does not verify all answer 404 with the site's own page.
for (const path of ["/no-such-page", "/wp-login.php", "/config.yml", "/s/not-a-real-token"]) {
  test(`${path} answers 404 in the site's design`, async ({ page }) => {
    const response = await page.goto(path);
    expect(response?.status()).toBe(404);
    await expect(page).toHaveTitle("Page not found — Papyrus");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("Page not found.");
    await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    await expect(page.locator("main").getByRole("link", { name: /Convert a file/ })).toHaveAttribute("href", "/convert");
  });
}
