/**
 * How a docs file becomes a URL. Browser-safe (no node:*), shared by the
 * loader, the link rewriter and the tests.
 */

/** Pages that stay on GitHub. Mirrors EXCLUDED in lib/content.ts. */
export const EXCLUDED_PAGES: readonly string[] = ["privacy-evidence.md", "MCP-LISTINGS.md"];

/** A file under docs/ that the site publishes: top-level or guides/ Markdown. */
export function isPublished(rel: string): boolean {
  return /^(guides\/)?[^/]+\.md$/.test(rel) && !EXCLUDED_PAGES.includes(rel);
}

/** `IR.md` → `["ir"]`, `guides/rag-langchain.md` → `["guides", "rag-langchain"]`. */
export function slugsOf(rel: string): string[] {
  return rel
    .replace(/\.mdx?$/, "")
    .split("/")
    .map((part) => part.toLowerCase());
}
