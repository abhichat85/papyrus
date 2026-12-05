import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { MIXED, mockConvert, upload } from "./fixtures/convert";
import { PAGES } from "./pages";

/** axe's serious and critical findings, one readable line per offending node. */
async function seriousViolations(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"]).analyze();
  return violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .flatMap((v) => v.nodes.map((node) => `${v.id} (${v.impact}): ${node.target.join(" ")} — ${node.failureSummary?.split("\n")[1]?.trim() ?? v.help}`));
}

test.describe("axe", () => {
  for (const path of PAGES) {
    test(`${path} has no serious or critical violations`, async ({ page }) => {
      await page.goto(path);
      expect(await seriousViolations(page)).toEqual([]);
    });
  }

  test("/convert with a finished batch has no serious or critical violations", async ({ page }) => {
    await mockConvert(page, MIXED);
    await page.goto("/convert");
    await page.setInputFiles("input[type=file]", ["a.pdf", "b.pdf", "c.docx"].map(upload));
    await expect(page.getByText("3 of 3 finished")).toBeVisible();
    expect(await seriousViolations(page)).toEqual([]);
  });
});

/** Whether the page can be scrolled sideways at this width. */
async function sideScroll(page: Page) {
  return page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
}

test.describe("at 375 px", () => {
  test.use({ viewport: { width: 375, height: 812 } });
  for (const path of PAGES) {
    test(`${path} has no horizontal scroll`, async ({ page }) => {
      await page.goto(path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
    });
  }

  test("/convert with a finished batch has no horizontal scroll", async ({ page }) => {
    await mockConvert(page, MIXED);
    await page.goto("/convert");
    await page.setInputFiles("input[type=file]", ["a.pdf", "b.pdf", "c.docx"].map(upload));
    await expect(page.getByText("3 of 3 finished")).toBeVisible();
    expect(await sideScroll(page)).toBeLessThanOrEqual(0);
  });

  test("the batch list's actions are at least 44 px tall", async ({ page }) => {
    await mockConvert(page, MIXED);
    await page.goto("/convert");
    await page.setInputFiles("input[type=file]", ["a.pdf", "b.pdf", "c.docx"].map(upload));
    await expect(page.getByText("3 of 3 finished")).toBeVisible();
    const targets = page.locator(".batch-pick, .batch-md, .batch-actions button");
    const count = await targets.count();
    expect(count).toBeGreaterThan(0);
    for (let i = 0; i < count; i += 1) {
      const box = await targets.nth(i).boundingBox();
      expect(box?.height, await targets.nth(i).innerText()).toBeGreaterThanOrEqual(44);
      expect(box?.width, await targets.nth(i).innerText()).toBeGreaterThanOrEqual(44);
    }
  });
});

// The footer's five columns are tightest just above the 960 px break.
test.describe("at 1024 px", () => {
  test.use({ viewport: { width: 1024, height: 800 } });
  for (const path of ["/", "/convert", "/core", "/pricing", "/tools"]) {
    test(`${path} has no horizontal scroll and every footer link fits its column on one line`, async ({ page }) => {
      await page.goto(path);
      expect(await sideScroll(page)).toBeLessThanOrEqual(0);
      const clipped = await page.locator("footer a").evaluateAll((links) =>
        links
          .filter((a) => {
            const link = a.getBoundingClientRect();
            // A footer column is a nav (or the brand block); a link that runs past it collides with the next one.
            const column = (a.closest("nav, .footer-brand, .footer-base") ?? a.parentElement!).getBoundingClientRect();
            // An inline link that wraps has one client rect per line.
            return link.right > column.right + 1 || a.getClientRects().length > 1;
          })
          .map((a) => a.textContent),
      );
      expect(clipped).toEqual([]);
    });
  }
});
