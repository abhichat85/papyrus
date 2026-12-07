import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { CLAIMS, buildClaims, claim } from "./claims";
import { PRIVACY_SECTIONS } from "./privacy";
import { GITHUB } from "./site";

const RESULTS = readFileSync(path.join(__dirname, "..", "content", "RESULTS.md"), "utf8");

/** A row of RESULTS.md's tables, as its cells with the bold markers taken off. */
function row(label: string): string[] {
  const line = RESULTS.split("\n").find((l) => l.startsWith(`| ${label} |`));
  if (!line) throw new Error(`RESULTS.md has no row "${label}"`);
  return line
    .split("|")
    .slice(2, -1)
    .map((cell) => cell.replace(/\*\*/g, "").trim());
}

const SITE_EVIDENCE = ["/benchmark", "/formats", "/privacy", "/pricing"];

describe("CLAIMS", () => {
  it("has unique ids", () => {
    const ids = CLAIMS.map((c) => c.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("links every claim to its evidence: the benchmark, the formats, the privacy or pricing page, or a docs page", () => {
    // NEXT_PUBLIC_DOCS_URL unset: docs pages are the docs' own Markdown on GitHub, as DOCS_URL falls back to GitHub.
    for (const c of buildClaims(undefined)) {
      const ok = SITE_EVIDENCE.some((p) => c.href === p || c.href.startsWith(`${p}#`)) || c.href.startsWith(`${GITHUB}/blob/main/docs/`);
      expect(ok, `${c.id} → ${c.href}`).toBe(true);
    }
    // Set: docs pages are on the docs site.
    for (const c of buildClaims("https://docs.example.test/")) {
      const ok = SITE_EVIDENCE.some((p) => c.href === p || c.href.startsWith(`${p}#`)) || c.href.startsWith("https://docs.example.test/");
      expect(ok, `${c.id} → ${c.href}`).toBe(true);
    }
  });

  it("points /privacy links at a section the privacy page has", () => {
    const ids = new Set(PRIVACY_SECTIONS.map((s) => s.id));
    for (const c of CLAIMS.filter((c) => c.href.startsWith("/privacy#"))) {
      expect(ids.has(c.href.slice("/privacy#".length)), `${c.id} → ${c.href}`).toBe(true);
    }
  });

  it("never says 'no AI', 'no model' or 'nothing is stored'", () => {
    for (const c of CLAIMS) {
      const words = [c.text, c.figure ?? "", c.detail ?? ""].join(" ");
      expect(words, c.id).not.toMatch(/no AI|no model|nothing is stored/i);
    }
  });

  it("finds a claim by id, and refuses an unknown one", () => {
    expect(claim("speed").href).toMatch(/^\/benchmark/);
    expect(() => claim("nope")).toThrow();
  });
});

describe("benchmark claims match bench/RESULTS.md", () => {
  it("fastest median time per document of every tool", () => {
    const cells = row("median seconds per document");
    const nums = cells.map((c) => Number(c)).filter((n) => Number.isFinite(n));
    const papyrus = Number(cells[0]);
    expect(Number.isFinite(papyrus)).toBe(true);
    expect(nums.length).toBeGreaterThan(1);
    expect(papyrus).toBe(Math.min(...nums));
    expect(claim("speed").figure).toBe(`${cells[0]} s`);
    expect(claim("speed").detail).toContain(`${cells[0]} s`);
    expect(claim("speed").text).toMatch(/fastest median time per document/i);
  });

  it("PDF text recall", () => {
    const [papyrus, markitdown, docling] = row("**PDF** (7) text recall");
    expect(claim("pdf-text").figure).toBe(papyrus);
    expect(claim("pdf-text").detail).toContain(markitdown);
    expect(claim("pdf-text").detail).toContain(docling);
  });

  it("PDF heading recall", () => {
    const [papyrus, markitdown, docling] = row("PDF heading recall");
    expect(claim("pdf-headings").figure).toBe(papyrus);
    expect(markitdown).toBe("0%");
    expect(docling).toMatch(/^100%/);
    expect(claim("pdf-headings").detail).toMatch(/MarkItDown found none/);
    // Docling found every heading only in the PDFs it converted: the detail says which.
    const partial = docling.match(/\((\d+ of \d+) converted\)/);
    if (partial) expect(claim("pdf-headings").detail).toContain(`${partial[1]} PDFs it converted`);
  });
});
