import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { FALLBACK_UPLOAD_LIMIT_BYTES } from "./batch";
import { HOSTED_FILE_BYTES, HOSTED_FILE_LABEL, HOSTED_LIMITS_SHORT, HOSTED_PDF_PAGES } from "./limits";
import { TERMS_TEXT } from "./privacy";

const repo = (file: string) => readFileSync(new URL(`../../${file}`, import.meta.url), "utf8");

describe("hosted limits", () => {
  it("match what the hosted engine is deployed with", () => {
    const deploy = repo("deploy/cloudrun.sh");
    expect(deploy).toContain(`PAPYRUS_MAX_FILE_BYTES=${HOSTED_FILE_BYTES}`);
    expect(deploy).toContain(`PAPYRUS_MAX_PDF_PAGES=${HOSTED_PDF_PAGES}`);
    expect(HOSTED_FILE_LABEL).toBe(`${HOSTED_FILE_BYTES / (1024 * 1024)} MB`);
  });

  it("are what /terms#limits and docs/cloud.md state", () => {
    expect(TERMS_TEXT).toContain(`${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages of a PDF`);
    // Only PDFs are page-capped; a deck or a Word file is not "40 pages".
    expect(TERMS_TEXT).not.toContain("pages of a document");
    const cloud = repo("docs/cloud.md");
    expect(cloud).toContain(`**${HOSTED_FILE_LABEL}**`);
    expect(cloud).toContain(`**${HOSTED_PDF_PAGES} pages**`);
  });

  it("are the converter's fallback ceiling", () => {
    expect(FALLBACK_UPLOAD_LIMIT_BYTES).toBe(HOSTED_FILE_BYTES);
    expect(HOSTED_LIMITS_SHORT).toBe("4 MB, first 40 pages");
  });
});

/** Every non-test source file under the site's pages, components and lib. */
function sources(dir: string): string[] {
  const root = path.join(process.cwd(), dir);
  const out: string[] = [];
  const walk = (d: string) => {
    for (const name of readdirSync(d)) {
      const full = path.join(d, name);
      if (statSync(full).isDirectory()) {
        if (name !== "__golden__") walk(full);
      } else if (/\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name)) out.push(full);
    }
  };
  walk(root);
  return out;
}

describe("one source for the hosted figures", () => {
  it("no page, component or lib file hard-codes the hosted file size or page cap", () => {
    const hardCoded = /\b4 MB\b|\b40 pages\b|\bfirst 40\b|4194304|4,194,304/;
    const offenders = ["app", "components", "lib"]
      .flatMap(sources)
      .filter((file) => path.basename(file) !== "limits.ts")
      .filter((file) => hardCoded.test(readFileSync(file, "utf8")))
      .map((file) => path.relative(process.cwd(), file));
    expect(offenders).toEqual([]);
  });
});
