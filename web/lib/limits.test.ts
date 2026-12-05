import { readFileSync } from "node:fs";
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
    expect(TERMS_TEXT).toContain(`${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages`);
    const cloud = repo("docs/cloud.md");
    expect(cloud).toContain(`**${HOSTED_FILE_LABEL}**`);
    expect(cloud).toContain(`**${HOSTED_PDF_PAGES} pages**`);
  });

  it("are the converter's fallback ceiling", () => {
    expect(FALLBACK_UPLOAD_LIMIT_BYTES).toBe(HOSTED_FILE_BYTES);
    expect(HOSTED_LIMITS_SHORT).toBe("4 MB, first 40 pages");
  });
});
