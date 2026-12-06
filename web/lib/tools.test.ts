import { describe, expect, it } from "vitest";
import { TOOLS, toolCard } from "./tools";

describe("toolCard (each tool page's link preview)", () => {
  const pages = TOOLS.filter((tool) => !tool.href);

  it.each(pages.map((tool) => [tool.slug, tool] as const))("%s has a card of its own", (_slug, tool) => {
    const card = toolCard(tool);
    expect(card.first.length).toBeGreaterThan(0);
    expect(card.chips.length).toBeLessThanOrEqual(4);
    expect(card.chips).not.toContain(card.first);
    expect(card.points).toContain("Runs in your browser");
    // The preview font has no arrows.
    expect([card.first, ...card.chips].join(" ")).not.toMatch(/[←-⇿]/);
  });

  it("spells out the ↔ in a title", () => {
    const both = TOOLS.find((tool) => tool.title.includes("↔"));
    if (both) expect(toolCard(both).first).toBe(both.title.replace(/\s*↔\s*/g, " and "));
  });
});
