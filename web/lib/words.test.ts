import { describe, expect, it } from "vitest";
import { withArticle } from "./words";

describe("withArticle", () => {
  it.each([
    ["PDF", "a PDF"],
    ["Word", "a Word"],
    ["CSV", "a CSV"],
    ["JSON", "a JSON"],
    ["PowerPoint", "a PowerPoint"],
    ["EPUB", "an EPUB"],
    ["Excel", "an Excel"],
    ["HTML", "an HTML"],
  ])("%s -> %s", (label, phrase) => {
    expect(withArticle(label)).toBe(phrase);
  });
});
