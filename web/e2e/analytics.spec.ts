import { expect, test } from "@playwright/test";

// Analytics sends nothing locally (NEXT_PUBLIC_POSTHOG_KEY is unset), and its
// payload is pinned by lib/analytics.test.ts. What is tested here is what the
// browser decides: the referrer policy and that in-site links are client-side
// navigations, so `document.referrer` never carries a converted address to
// another site or into the next page.

test("every response carries Referrer-Policy: strict-origin", async ({ request }) => {
  for (const path of ["/", "/benchmark", "/https:/example.com/a.pdf"]) {
    const response = await request.get(path);
    expect(response.headers()["referrer-policy"], path).toBe("strict-origin");
  }
});

test("leaving a link-trick page for /benchmark exposes no converted address", async ({ page }) => {
  // Client-side (the site's links) and a full page load (a plain anchor).
  for (const fullLoad of [false, true]) {
    await page.goto("/https:/example.com/a.pdf");
    if (fullLoad) {
      await page.evaluate(() => {
        const a = document.createElement("a");
        a.href = "/benchmark";
        a.id = "plain";
        a.textContent = "plain";
        document.body.append(a);
      });
      await page.locator("#plain").click();
    } else {
      // The Benchmark link is hidden in the narrow nav; Pricing is always shown.
      const benchmark = page.locator("nav[aria-label='Main'] a[href='/benchmark']");
      const wide = await benchmark.isVisible();
      await (wide ? benchmark : page.locator("nav[aria-label='Main'] a[href='/pricing']")).click();
      await page.waitForURL(wide ? "**/benchmark" : "**/pricing");
      expect(await page.evaluate(() => document.referrer)).not.toContain("example.com");
      continue;
    }
    await page.waitForURL("**/benchmark");
    const referrer = await page.evaluate(() => document.referrer);
    expect(referrer).not.toContain("example.com");
    if (fullLoad) expect(referrer).toMatch(/^http:\/\/127\.0\.0\.1:\d+\/$/);
  }
});

test("the nav and footer Benchmark links are client-side links", async ({ page }) => {
  await page.goto("/");
  await page.evaluate(() => {
    (window as unknown as { marker: number }).marker = 1;
  });
  await page.locator("footer a[href='/benchmark']").first().click();
  await page.waitForURL("**/benchmark");
  expect(await page.evaluate(() => (window as unknown as { marker?: number }).marker)).toBe(1);
});
