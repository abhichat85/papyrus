import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import formats from "../content/formats.json";
import { HOSTED_FILE_LABEL } from "../lib/limits";
import { FORMAT_PAGES, familyNamed, hostedLimitsFor, localLimitsOf } from "../lib/format-pages";

const ROUTES = ["/formats", ...FORMAT_PAGES.map((page) => `/convert/${page.slug}`)];

/** The page's local limit: formats.json's text, or its "Locally:" part where it states both. */
function limitsOf(family: string): string {
  return localLimitsOf(familyNamed(family));
}

test.describe("format pages", () => {
  for (const path of ROUTES) {
    test(`${path} answers 200 with one h1, a canonical link and an og:image`, async ({ page }) => {
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      await expect(page.locator("h1")).toHaveCount(1);
      const canonical = await page.locator('link[rel="canonical"]').getAttribute("href");
      expect(canonical).toMatch(new RegExp(`${path.replace(/\//g, "\\/")}$`));
      const og = await page.locator('meta[property="og:image"]').first().getAttribute("content");
      expect(og).toBeTruthy();
    });

    test(`${path} has no serious or critical axe findings`, async ({ page }) => {
      await page.goto(path);
      const { violations } = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "best-practice"])
        .analyze();
      const serious = violations
        .filter((v) => v.impact === "serious" || v.impact === "critical")
        .flatMap((v) => v.nodes.map((node) => `${v.id}: ${node.target.join(" ")}`));
      expect(serious).toEqual([]);
    });
  }

  for (const format of FORMAT_PAGES) {
    test(`/convert/${format.slug} serves its own Open Graph image`, async ({ page, request }) => {
      await page.goto(`/convert/${format.slug}`);
      const og = await page.locator('meta[property="og:image"]').first().getAttribute("content");
      const image = await request.get(new URL(og!).pathname);
      expect(image.status()).toBe(200);
      expect(image.headers()["content-type"]).toContain("image/png");
    });
  }
});

// Review focus: a phone with JavaScript slow to load still reads the page.
test.describe("before the converter hydrates", () => {
  test.use({ javaScriptEnabled: false });

  for (const format of FORMAT_PAGES) {
    test(`/convert/${format.slug} renders its limits and example without JavaScript`, async ({ page }) => {
      await page.goto(`/convert/${format.slug}`);
      await expect(page.locator("h1")).toBeVisible();
      await expect(page.getByText(limitsOf(format.family), { exact: false }).first()).toBeVisible();
      // The site's own ceiling sits beside the engine's, never the 50 MB local one alone.
      await expect(page.getByText(hostedLimitsFor(format), { exact: false }).first()).toBeVisible();
      await expect(page.locator(".format-example pre").first()).toBeVisible();
      await expect(page.locator('a[href="/privacy"]').first()).toBeVisible();
      // `papyrus convert` takes paths; a URL there would be a command that fails.
      expect(await page.locator("main").innerText()).not.toMatch(/papyrus convert\s+\S*:\/\//);
    });
  }

  test("/formats labels the engine's limits as Papyrus Core's and shows the site's beside them", async ({ page }) => {
    await page.goto("/formats");
    await expect(page.getByRole("columnheader", { name: /Papyrus Core limits/ })).toBeVisible();
    await expect(page.getByRole("columnheader", { name: /On this site/ })).toBeVisible();
    const word = page.getByRole("row").filter({ has: page.getByRole("rowheader", { name: "Word (DOCX)" }) });
    await expect(word).toContainText("50 MB per file.");
    await expect(word).toContainText(`${HOSTED_FILE_LABEL} per file.`);
  });

  test("/formats renders the full matrix without JavaScript", async ({ page }) => {
    await page.goto("/formats");
    for (const family of formats.families) {
      await expect(page.getByRole("rowheader", { name: family.family }).first()).toBeVisible();
    }
  });
});

test.describe("at 375 px", () => {
  test.use({ viewport: { width: 375, height: 812 } });
  for (const path of ROUTES) {
    test(`${path} has no horizontal scroll`, async ({ page }) => {
      await page.goto(path);
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
    });
  }
});

test.describe("the preset converter", () => {
  test("names the format and leads with its sample, and still takes any file", async ({ page }) => {
    await page.goto("/convert/csv");
    await expect(page.getByRole("heading", { name: "Drop a CSV file" })).toBeVisible();
    await expect(page.locator(".samples button").first()).toHaveText("sample.csv");
    expect(await page.locator("input[type=file]").getAttribute("accept")).toBeNull();
  });

  test("the plain converter is unchanged", async ({ page }) => {
    await page.goto("/convert");
    await expect(page.getByRole("heading", { name: "Drop documents" })).toBeVisible();
    await expect(page.locator(".samples button").first()).toHaveText("annual-report.pdf");
  });

  test("the website page converts a link instead of a file", async ({ page }) => {
    await page.goto("/convert/website");
    await expect(page.locator("form.link-form input")).toBeVisible();
    await expect(page.locator("input[type=file]")).toHaveCount(0);
  });
});
