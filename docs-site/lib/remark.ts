import path from "node:path";
import { DOCS_DIR } from "./content";
import { resolveDocHref } from "./links";

/**
 * The docs in docs/ are plain Markdown without frontmatter, kept readable
 * on GitHub. This plugin adapts each one to a site page at compile time:
 *
 * - the first `# ` heading becomes the page title (and leaves the body,
 *   since the layout renders the title),
 * - the first paragraph becomes the page description (it stays in the body),
 * - relative links are resolved to site routes or GitHub (lib/links.ts).
 */
type Node = { type: string; depth?: number; url?: string; value?: string; children?: Node[] };
type File = { path: string; data: { frontmatter?: Record<string, unknown> } };

function textOf(node: Node): string {
  if (typeof node.value === "string") return node.value;
  return (node.children ?? []).map(textOf).join("");
}

function visitLinks(node: Node, fn: (node: Node) => void) {
  if ((node.type === "link" || node.type === "definition") && typeof node.url === "string") fn(node);
  for (const child of node.children ?? []) visitLinks(child, fn);
}

export function remarkDocsPage() {
  // Typed loosely so it fits unified's Pluggable without importing its types.
  return (root: unknown, vfile: unknown) => {
    const tree = root as Node;
    const file = vfile as File;
    const rel = path.relative(DOCS_DIR, file.path).split(path.sep).join("/");
    const frontmatter = (file.data.frontmatter ??= {});
    const children = tree.children ?? [];

    const h1 = children.findIndex((node) => node.type === "heading" && node.depth === 1);
    if (h1 !== -1) {
      frontmatter.title ??= textOf(children[h1]).trim();
      children.splice(h1, 1);
    }
    const lede = children.find((node) => node.type === "paragraph");
    if (lede) frontmatter.description ??= textOf(lede).replace(/\s+/g, " ").trim();

    visitLinks(tree, (node) => {
      node.url = resolveDocHref(rel, node.url!);
    });
  };
}
