import { expect, test } from "@playwright/test";
import { CLAIMS } from "../lib/claims";
import { GITHUB } from "../lib/site";

// Builder words stay out of the first screenful's copy: the hero and the two sections under it.
// The embedded converter is exempt: its tab names are the tool's own labels, not page copy.
const JARGON = /\b(RAG|chunks?|IR|MCP)\b/i;

for (const viewport of [
  { width: 1440, height: 900 },
  { width: 1280, height: 800 },
]) {
  test.describe(`at ${viewport.width}×${viewport.height}`, () => {
    test.use({ viewport });

    test("the converter's drop zone starts inside the first viewport", async ({ page }) => {
      await page.goto("/");
      const box = await page.locator("#convert .drop").first().boundingBox();
      expect(box).not.toBeNull();
      expect(box!.y).toBeGreaterThanOrEqual(0);
      expect(box!.y).toBeLessThan(viewport.height);
      // And its first action, so a visitor can convert without scrolling.
      const choose = await page.locator("#convert .drop").getByRole("button", { name: "Choose files" }).boundingBox();
      expect(choose!.y + choose!.height).toBeLessThanOrEqual(viewport.height);
    });
  });
}

test.describe("home", () => {
  test.use({ viewport: { width: 1440, height: 900 } });

  test("the hero has both calls to action, pointing at the converter and GitHub", async ({ page }) => {
    await page.goto("/");
    const hero = page.locator("header.hero");
    await expect(hero.getByRole("link", { name: "Convert a file" })).toHaveAttribute("href", "#convert");
    await expect(hero.getByRole("link", { name: "Explore on GitHub" })).toHaveAttribute("href", GITHUB);
  });

  test("the head links the favicon, the SVG icon and the Apple touch icon, and each one serves", async ({ page, request }) => {
    await page.goto("/");
    const icons: [string, string][] = [
      ['link[rel="icon"][type="image/x-icon"]', "image/x-icon"],
      ['link[rel="icon"][type="image/svg+xml"]', "image/svg+xml"],
      ['link[rel="apple-touch-icon"]', "image/png"],
    ];
    for (const [selector, type] of icons) {
      const href = await page.locator(selector).first().getAttribute("href");
      expect(href, selector).toBeTruthy();
      const response = await request.get(href!);
      expect(response.status(), href!).toBe(200);
      expect(response.headers()["content-type"]).toContain(type);
    }
    // The link trick must not swallow the icons.
    expect((await request.get("/favicon.ico")).status()).toBe(200);
  });

  test("every claim on the page is a link to its evidence", async ({ page }) => {
    await page.goto("/");
    const claims = page.locator("[data-claim]");
    expect(await claims.count()).toBeGreaterThanOrEqual(4);
    const bad = await claims.evaluateAll((els) =>
      els
        .filter((el) => !(el.matches("a[href]") || el.querySelector("a[href]")))
        .map((el) => el.getAttribute("data-claim")),
    );
    expect(bad).toEqual([]);
    for (const el of await claims.all()) {
      const id = await el.getAttribute("data-claim");
      const expected = CLAIMS.find((c) => c.id === id);
      expect(expected, `unknown claim ${id}`).toBeTruthy();
      const link = (await el.evaluate((e) => e.matches("a"))) ? el : el.locator("a").first();
      await expect(link).toHaveAttribute("href", expected!.href);
    }
  });

  test("the hero shows the four claim chips, the speed claim among them", async ({ page }) => {
    await page.goto("/");
    const hero = page.locator("header.hero");
    for (const id of ["free", "no-llm", "same-output", "speed"]) {
      await expect(hero.locator(`[data-claim="${id}"]`)).toHaveCount(1);
    }
    await expect(hero.locator('[data-claim="speed"]')).toContainText("Fastest median time per document of all tools tested");
  });

  test("the hero and the two sections under it use no builder jargon", async ({ page }) => {
    await page.goto("/");
    const text = await page.evaluate(() => {
      const hero = document.querySelector("header.hero") as HTMLElement;
      const after: HTMLElement[] = [];
      let next = hero.nextElementSibling;
      while (next && after.length < 2) {
        if (next.tagName === "SECTION") after.push(next as HTMLElement);
        next = next.nextElementSibling;
      }
      // The page's copy without the converter: hide #convert while the rendered text is read.
      const converter = document.getElementById("convert") as HTMLElement;
      converter.style.display = "none";
      const copy = [hero, ...after].map((el) => el.innerText).join("\n");
      converter.style.display = "";
      return copy;
    });
    expect(text).toContain("Agent-ready Markdown.");
    expect(text).not.toContain("Drop documents");
    expect(text).not.toMatch(JARGON);
  });

  test("the free chip's evidence says Papyrus Cloud is free, open source and needs no sign-up", async ({ page }) => {
    const href = CLAIMS.find((c) => c.id === "free")!.href;
    expect(href).toBe("/pricing#plan-cloud");
    await page.goto(href);
    const plan = page.locator("#plan-cloud");
    await expect(plan).toContainText("Papyrus Cloud");
    await expect(plan).toContainText("Free");
    await expect(plan).toContainText("no sign-up");
    await expect(plan).toContainText("open-source");
  });

  test("the developer section is one tabbed panel: CLI, Python, API, MCP, Docker", async ({ page }) => {
    await page.goto("/");
    const tabs = page.locator("#developers [role=tab]");
    await expect(tabs).toHaveCount(5);
    await expect(tabs.nth(0)).toContainText("Command line");
    await expect(tabs.nth(1)).toContainText("Python");
    await expect(tabs.nth(2)).toContainText("API");
    await expect(tabs.nth(3)).toContainText("MCP");
    await expect(tabs.nth(4)).toContainText("Docker");
    await tabs.nth(3).click();
    await expect(page.locator("#developers [role=tabpanel]")).toContainText("claude mcp add papyrus");
  });

  test("the sections run in the 1.0 order, without #who or #pipeline", async ({ page }) => {
    await page.goto("/");
    const ids = await page.locator("body section[id]").evaluateAll((els) => els.map((el) => el.id));
    expect(ids).toEqual(["proof", "developers", "structure", "local", "faq", "start"]);
    await expect(page.locator("#who, #pipeline, #use, section#mcp")).toHaveCount(0);
  });

  test("the claims' anchors exist on the pages they point to", async ({ page }) => {
    const anchored = [...new Set(CLAIMS.map((c) => c.href).filter((href) => href.startsWith("/") && href.includes("#")))];
    for (const href of anchored) {
      await page.goto(href);
      await expect(page.locator(`#${href.split("#")[1]}`), href).toHaveCount(1);
    }
  });
});

test.describe("home at 375 px", () => {
  test.use({ viewport: { width: 375, height: 812 } });

  test("has no horizontal scroll", async ({ page }) => {
    await page.goto("/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  });
});
