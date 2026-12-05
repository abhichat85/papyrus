import { expect, test, type Page } from "@playwright/test";
import { MCP_ADD, MCP_ADD_OCR, MCP_SERVER, MCP_SERVER_OCR } from "../lib/install";

/** The server entry a Cursor link carries, read back the way Cursor reads it. */
async function cursorServer(page: Page) {
  const href = await page.locator(".agent-install").getByRole("link", { name: "Install in Cursor" }).getAttribute("href");
  return JSON.parse(Buffer.from(new URL(href!).searchParams.get("config")!, "base64").toString("utf8"));
}

for (const path of ["/core", "/"]) {
  test.describe(`install in your coding agent on ${path}`, () => {
    test("offers a one-click https link for each host, and the lines to copy", async ({ page }) => {
      await page.goto(path);
      const control = page.locator(".agent-install");
      await expect(control).toHaveCount(1);
      for (const host of ["Cursor", "VS Code", "VS Code Insiders", "LM Studio"]) {
        const href = await control.getByRole("link", { name: `Install in ${host}`, exact: true }).getAttribute("href");
        expect(new URL(href!).protocol, host).toBe("https:");
      }
      await expect(control.locator(".agent-row-code").first()).toHaveText(MCP_ADD);
      expect(await cursorServer(page)).toEqual(MCP_SERVER);
      await expect(control.getByRole("button", { name: "Copy prompt for your coding agent" })).toBeVisible();
    });

    test("the OCR switch changes every link and line together", async ({ page }) => {
      await page.goto(path);
      const control = page.locator(".agent-install");
      await control.getByLabel(/Read scanned pages/).check();
      await expect(control.locator(".agent-row-code").first()).toHaveText(MCP_ADD_OCR);
      await expect(control.locator(".agent-row-code--block")).toContainText("papyrus-engine[ocr]");
      expect(await cursorServer(page)).toEqual(MCP_SERVER_OCR);
    });
  });
}

test("copying says so to screen readers and puts the line on the clipboard", async ({ page, context, browserName }) => {
  test.skip(browserName !== "chromium", "clipboard permissions are Chromium's");
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.goto("/core");
  const control = page.locator(".agent-install");
  // From the keyboard: focus the button and press Enter.
  await control.getByRole("button", { name: "Copy the Claude Code command" }).focus();
  await page.keyboard.press("Enter");
  await expect(control.getByRole("status")).toHaveText("Claude Code command copied");
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(MCP_ADD);
});
