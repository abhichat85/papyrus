/**
 * The Markdown in docs/ links with relative paths (`IR.md`, `../mcp.md`),
 * which work on GitHub. On the docs site a link to a published page goes
 * to that page's route; the IR schema is served from the site; anything
 * else (excluded pages, files outside docs/) goes to GitHub.
 */
import { isPublished, slugsOf } from "./slugs";

export const REPO_BLOB = "https://github.com/abhichat85/papyrus/blob/main";

/** Posix path normalisation without node:path, so this also runs in the browser. */
function normalize(parts: string[]): string[] {
  const out: string[] = [];
  for (const part of parts) {
    if (part === "" || part === ".") continue;
    if (part === "..") {
      if (out.length && out[out.length - 1] !== "..") out.pop();
      else out.push("..");
    } else out.push(part);
  }
  return out;
}

/**
 * @param from - the linking page, relative to docs/ (`guides/ci.md`)
 * @param href - the link as written in the Markdown
 */
export function resolveDocHref(from: string, href: string): string {
  if (/^[a-z][a-z0-9+.-]*:/i.test(href) || href.startsWith("#") || href.startsWith("/") || href.startsWith("//")) {
    return href;
  }
  const hashAt = href.search(/[?#]/);
  const target = hashAt === -1 ? href : href.slice(0, hashAt);
  const suffix = hashAt === -1 ? "" : href.slice(hashAt);
  if (!target) return href;

  const fromDir = from.split("/").slice(0, -1);
  const resolved = normalize([...fromDir, ...target.split("/")]);

  // Outside docs/: a repo file.
  if (resolved[0] === "..") {
    return `${REPO_BLOB}/${normalize(["docs", ...resolved]).join("/")}${suffix}`;
  }
  const rel = resolved.join("/");
  if (rel === "ir.schema.json") return `/ir.schema.json${suffix}`;
  if (isPublished(rel)) return `/${slugsOf(rel).join("/")}${suffix}`;
  return `${REPO_BLOB}/docs/${rel}${suffix}`;
}
