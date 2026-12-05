import { renderMarkdown } from "@/lib/content";

/**
 * The repo's Markdown, rendered at build time. renderMarkdown escapes raw HTML and only lets
 * http(s), mailto and relative URLs through; it is built for our own trusted Markdown, not as a
 * general-purpose sanitiser for arbitrary user content.
 */
export default function DocBody({
  markdown,
  shiftHeadings = 1,
  linkBase,
}: {
  markdown: string;
  shiftHeadings?: number;
  /** Where the source's relative links point (see linkBaseFor). */
  linkBase?: string;
}) {
  return (
    <div className="doc" dangerouslySetInnerHTML={{ __html: renderMarkdown(markdown, { shiftHeadings, linkBase }) }} />
  );
}
