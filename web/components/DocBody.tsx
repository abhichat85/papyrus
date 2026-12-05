import { renderMarkdown } from "@/lib/content";

/** The repo's Markdown, rendered at build time. renderMarkdown never emits raw HTML. */
export default function DocBody({ markdown, shiftHeadings = 1 }: { markdown: string; shiftHeadings?: number }) {
  return <div className="doc" dangerouslySetInnerHTML={{ __html: renderMarkdown(markdown, { shiftHeadings }) }} />;
}
