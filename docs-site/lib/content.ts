import { readdirSync } from "node:fs";
import path from "node:path";
import { EXCLUDED_PAGES, PUBLISHED_FOLDERS, isPublished } from "./slugs";

/**
 * The docs site renders the canonical Markdown in the repo's `docs/`
 * folder; nothing is copied into this app. Node-only: read by
 * source.config.ts and the tests, both run from docs-site/ (as Fumadocs
 * resolves the collection's `dir` against the working directory too).
 */
export const DOCS_DIR_RELATIVE = "../docs";
export const DOCS_DIR = path.resolve(process.cwd(), DOCS_DIR_RELATIVE);

/** Pages that stay on GitHub: internal evidence and listing checklists. */
export const EXCLUDED = EXCLUDED_PAGES;

/** Paths relative to docs/, sorted: every published page and nothing else (never `superpowers/`). */
export function listContentFiles(dir: string = DOCS_DIR): string[] {
  const files: string[] = [];
  for (const folder of ["", ...PUBLISHED_FOLDERS]) {
    for (const name of readdirSync(path.join(dir, folder))) {
      const rel = folder ? `${folder}/${name}` : name;
      if (isPublished(rel)) files.push(rel);
    }
  }
  return files.sort();
}

/** The text of the first `# ` heading: every docs page opens with one. */
export function titleOf(markdown: string): string | undefined {
  return /^# +(.+?)\s*#*\s*$/m.exec(markdown)?.[1];
}
