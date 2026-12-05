import { readFileSync } from "node:fs";
import path from "node:path";
import { Marked, type Tokens } from "marked";
import { GITHUB } from "./site";

/**
 * The site renders the repo's own Markdown. Vercel deploys web/ alone, so
 * the sources are copied into web/content/ by scripts/sync_web_content.py,
 * and a test keeps the copies identical.
 */
export type ContentName = "RESULTS" | "PROFILE" | "CHANGELOG" | "SECURITY";

/** Where each copy comes from in the repo (scripts/sync_web_content.py). */
const SOURCES: Record<ContentName, string> = {
  RESULTS: "bench/RESULTS.md",
  PROFILE: "bench/PROFILE.md",
  CHANGELOG: "CHANGELOG.md",
  SECURITY: "SECURITY.md",
};

/**
 * The GitHub folder a content file's relative links are written against.
 * `results/report.md` in bench/RESULTS.md means bench/results/report.md in
 * the repo, which the site doesn't serve.
 */
export function linkBaseFor(name: ContentName): string {
  const dir = path.posix.dirname(SOURCES[name]);
  return `${GITHUB}/blob/main/${dir === "." ? "" : `${dir}/`}`;
}

export function readContent(name: ContentName): string {
  return readFileSync(path.join(process.cwd(), "content", `${name}.md`), "utf8");
}

const escapeHtml = (text: string) =>
  text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");

// DOMPurify needs a DOM, which the server doesn't have. Instead no raw HTML
// is ever emitted: HTML in the Markdown is shown as text, and the only URLs
// that survive are http(s), mailto, and relative or fragment links.
const SAFE_URL = /^(https?:|mailto:|#|\/|\.{0,2}\/|[^:]*$)/i;

/**
 * Whether a link or image URL may be emitted. Control characters and
 * whitespace can hide a scheme ("java\tscript:"), and an HTML entity can
 * spell the colon ("javascript&colon;", "&#58;", "&#x3a;") because the
 * browser decodes entities in attributes. So an "&" anywhere before the
 * first "/", "?" or "#" is refused outright: a real scheme or host never
 * needs one, while query strings still may.
 */
export function isSafeUrl(href: string): boolean {
  const compact = href.replace(/[\u0000-\u0020\u007f-\u009f]/g, "");
  if (/^[^/?#]*&/.test(compact)) return false;
  return SAFE_URL.test(compact);
}

const parser = new Marked({
  gfm: true,
  breaks: false,
  renderer: {
    html: (token: Tokens.HTML | Tokens.Tag) => escapeHtml(token.text),
  },
  walkTokens(token) {
    if (token.type === "link" || token.type === "image") {
      if (!isSafeUrl(token.href)) token.href = "#";
    }
  },
});

export function renderMarkdown(md: string, options: { shiftHeadings?: number; linkBase?: string } = {}): string {
  // Tables and code blocks scroll sideways on a phone; tabindex lets a
  // keyboard reach them to scroll (WCAG 2.1.1, axe scrollable-region-focusable).
  let html = (parser.parse(md, { async: false }) as string).replace(/<(table|pre)>/g, '<$1 tabindex="0">');
  // A relative link (no scheme, not site-absolute, not a fragment) points into
  // the repo next to the source file, so it is resolved against linkBase.
  // isSafeUrl has already run, so what is prefixed here holds no scheme.
  const base = options.linkBase;
  if (base) {
    html = html.replace(/<a href="(?![a-z][a-z0-9+.-]*:|\/|#)([^"]*)"/gi, (_m, href: string) => `<a href="${base}${href.replace(/^\.\//, "")}"`);
  }
  const shift = options.shiftHeadings ?? 0;
  if (!shift) return html;
  return html.replace(/<(\/?)h([1-6])(?=[\s>])/g, (_m, slash: string, level: string) => {
    return `<${slash}h${Math.min(6, Number(level) + shift)}`;
  });
}

/** Peel a document's leading `# Title` off, so a page can use it as its own heading. */
export function splitTitle(md: string): { title: string; body: string } {
  const match = /^#\s+(.+?)\s*\n+/.exec(md);
  if (!match) return { title: "", body: md };
  return { title: match[1], body: md.slice(match[0].length) };
}
