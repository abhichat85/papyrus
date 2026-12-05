import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";
import { unzipSync } from "fflate";
import { MIXED, PASSWORD_ERROR, mockConvert, upload } from "./fixtures/convert";

const BATCH = ["a.pdf", "b.pdf", "c.docx"];

/** Open /convert with the mixed batch mocked, add all three files, and wait until every one has finished. */
async function runMixedBatch(page: Page) {
  const calls = await mockConvert(page, MIXED);
  await page.goto("/convert");
  await page.setInputFiles("input[type=file]", BATCH.map(upload));
  await expect(page.getByText("3 of 3 finished")).toBeVisible();
  return calls;
}

function row(page: Page, name: string) {
  return page.getByRole("listitem").filter({ hasText: name });
}

test("a mixed batch finishes, and the failure says why", async ({ page }) => {
  const calls = await runMixedBatch(page);
  await expect(row(page, "a.pdf")).toContainText("Done");
  await expect(row(page, "b.pdf")).toContainText(PASSWORD_ERROR);
  await expect(row(page, "b.pdf")).toContainText("request req-b-422");
  await expect(row(page, "c.docx")).toContainText("Done");
  // The rate limit was waited out, not counted as a failure.
  expect(calls["c.docx"]).toBe(2);
  await expect(page.getByRole("button", { name: /Download all/ })).toBeEnabled();
});

test("Download all gives a zip with one .md per finished file", async ({ page }) => {
  await runMixedBatch(page);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: /Download all/ }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("papyrus-markdown.zip");
  const files = unzipSync(new Uint8Array(await readFile(await download.path())));
  expect(Object.keys(files).sort()).toEqual(["a.md", "c.md"]);
  expect(new TextDecoder().decode(files["a.md"])).toContain("# Executive Summary");
  // c.docx took the 429 retry first; its Markdown must still be the successful answer.
  expect(new TextDecoder().decode(files["c.md"])).toContain("# Executive Summary");
});

test("a finished file downloads as .md, and as the agent package", async ({ page }) => {
  await runMixedBatch(page);
  const [md] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: /download a\.pdf as Markdown/ }).click(),
  ]);
  expect(md.suggestedFilename()).toBe("a.md");
  const [pkg] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download package" }).click(),
  ]);
  expect(pkg.suggestedFilename()).toBe("a-papyrus.zip");
  const files = unzipSync(new Uint8Array(await readFile(await pkg.path())));
  expect(Object.keys(files)).toContain("manifest.json");
});

test("status changes are announced", async ({ page }) => {
  await runMixedBatch(page);
  const log = page.locator("[aria-live=polite]");
  await expect(log).toHaveAttribute("role", "log");
  await expect(log).toContainText("c.docx: Done");
});

test("the converter works by keyboard alone", async ({ page, isMobile }) => {
  test.skip(isMobile, "a phone has no Tab key; the desktop project covers keyboard use");
  await mockConvert(page, MIXED);
  await page.goto("/convert");

  /** Press Tab until `name` has focus, as a keyboard user would. */
  async function tabTo(name: RegExp) {
    for (let i = 0; i < 80; i += 1) {
      await page.keyboard.press("Tab");
      const focused = await page.evaluate(() => document.activeElement?.textContent ?? "");
      if (name.test(focused)) return;
    }
    throw new Error(`Tab never reached ${name}`);
  }

  await tabTo(/^Choose files$/);
  await expect(page.getByRole("button", { name: "Choose files" })).toBeFocused();
  const [chooser] = await Promise.all([page.waitForEvent("filechooser"), page.keyboard.press("Enter")]);
  expect(chooser.isMultiple()).toBe(true);
  await chooser.setFiles(BATCH.map(upload));

  // The chooser's button is gone once files are in; focus moves to its replacement.
  await expect(page.getByRole("button", { name: "Add files" })).toBeFocused();
  await expect(page.getByText("3 of 3 finished")).toBeVisible();

  const pick = row(page, "c.docx").locator(".batch-pick");
  await tabTo(/^c\.docx/);
  await expect(pick).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(pick).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".converter-bar")).toContainText("docx");
});
