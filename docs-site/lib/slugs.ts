/**
 * How a docs file becomes a URL. Browser-safe (no node:*), shared by the
 * loader, the link rewriter and the tests.
 */

/** Pages that stay on GitHub. Mirrors EXCLUDED in lib/content.ts. */
export const EXCLUDED_PAGES: readonly string[] = ["privacy-evidence.md", "MCP-LISTINGS.md"];

/** The folders under docs/ whose Markdown the site publishes, besides the top level. */
export const PUBLISHED_FOLDERS: readonly string[] = ["guides", "dev"];

/** A file under docs/ that the site publishes: top-level, guides/ or dev/ Markdown. */
export function isPublished(rel: string): boolean {
  return /^((guides|dev)\/)?[^/]+\.md$/.test(rel) && !EXCLUDED_PAGES.includes(rel);
}

/** `IR.md` → `["ir"]`, `guides/rag-langchain.md` → `["guides", "rag-langchain"]`. */
export function slugsOf(rel: string): string[] {
  return rel
    .replace(/\.mdx?$/, "")
    .split("/")
    .map((part) => part.toLowerCase());
}
