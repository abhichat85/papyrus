import { expect, test } from "@playwright/test";
import { TOOLS } from "../lib/tools";

// /tools and every tool page keep a link-preview image and their own
// og:title (a page's own Open Graph title used to drop the site's image).
const ROUTES = ["/tools", ...TOOLS.filter((tool) => !tool.href).map((tool) => `/tools/${tool.slug}`)];

for (const path of ROUTES) {
  test(`${path} serves an Open Graph image and title of its own`, async ({ page, request }) => {
    await page.goto(path);
    const title = await page.locator('meta[property="og:title"]').first().getAttribute("content");
    expect(title).toBeTruthy();
    expect(title).not.toBe("Papyrus — any file in, agent-ready Markdown out");
    const og = await page.locator('meta[property="og:image"]').first().getAttribute("content");
    const image = await request.get(new URL(og!).pathname);
    expect(image.status()).toBe(200);
    expect(image.headers()["content-type"]).toContain("image/png");
  });
}
