import { readFileSync } from "node:fs";
import path from "node:path";
import { Marked, type Tokens } from "marked";

/**
 * The site renders the repo's own Markdown. Vercel deploys web/ alone, so
 * the sources are copied into web/content/ by scripts/sync_web_content.py,
 * and a test keeps the copies identical.
 */
export type ContentName = "RESULTS" | "PROFILE" | "CHANGELOG" | "SECURITY";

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

export function renderMarkdown(md: string, options: { shiftHeadings?: number } = {}): string {
  const html = parser.parse(md, { async: false }) as string;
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
