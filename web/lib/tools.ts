/**
 * Every free tool on the site, in one list.
 *
 * The /tools index, each /tools/<slug> page, the count shown to visitors
 * and the sitemap all read from here, so a tool exists exactly when it is
 * listed — there is no hand-typed number anywhere. A tool is listed only
 * once it works.
 */

export type ToolCategory = "ai" | "text" | "data" | "pdf" | "images" | "study";

export type Tool = {
  slug: string;
  title: string;
  /** One line for the index card and the page's meta description. */
  summary: string;
  category: ToolCategory;
  /** Where the work happens. Only the Papyrus converter uses the server. */
  runs: "browser" | "server";
  /** A tool that lives elsewhere on the site rather than at /tools/<slug>. */
  href?: string;
};

export const CATEGORIES: { key: ToolCategory; title: string; blurb: string }[] = [
  { key: "ai", title: "Make it AI-ready", blurb: "Get documents and text into a shape a model can use." },
  { key: "text", title: "Text", blurb: "Count, clean, compare and rearrange text." },
  { key: "data", title: "Data", blurb: "Move tables between CSV, JSON and Markdown." },
  { key: "pdf", title: "PDF", blurb: "Merge, split and fix PDFs without uploading them." },
  { key: "images", title: "Images", blurb: "Shrink, resize and convert images in the browser." },
  { key: "study", title: "Study & work", blurb: "Small helpers for writing and focus." },
];

export const TOOLS: Tool[] = [
  {
    slug: "papyrus-converter",
    title: "Any file to Markdown",
    summary: "PDF, Word, PowerPoint, Excel and more, with tables and headings kept.",
    category: "ai",
    runs: "server",
    href: "/convert",
  },
  {
    slug: "token-counter",
    title: "Token counter",
    summary: "Estimate how many tokens a text uses and which context windows it fits.",
    category: "ai",
    runs: "browser",
  },
  {
    slug: "context-splitter",
    title: "Context splitter",
    summary: "Split long text into chunks that each fit a token budget, at paragraph breaks.",
    category: "ai",
    runs: "browser",
  },
  {
    slug: "clean-pdf-text",
    title: "Clean pasted PDF text",
    summary: "Rejoin broken lines and hyphenated words copied out of a PDF.",
    category: "ai",
    runs: "browser",
  },
  {
    slug: "markdown-preview",
    title: "Markdown preview",
    summary: "See Markdown rendered as you type, tables and code included.",
    category: "ai",
    runs: "browser",
  },
  {
    slug: "html-to-markdown",
    title: "HTML to Markdown",
    summary: "Turn HTML, or a selection pasted from any web page, into clean Markdown.",
    category: "ai",
    runs: "browser",
  },
  {
    slug: "word-counter",
    title: "Word counter",
    summary: "Words, characters, sentences, paragraphs and reading time.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "case-converter",
    title: "Case converter",
    summary: "UPPER, lower, Title, Sentence, camelCase, snake_case and kebab-case.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "remove-duplicate-lines",
    title: "Remove duplicate lines",
    summary: "Keep the first copy of every line, optionally ignoring case and spacing.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "sort-lines",
    title: "Sort lines",
    summary: "Alphabetical, natural, by length, reversed or shuffled.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "find-and-replace",
    title: "Find and replace",
    summary: "Plain text or regular expressions, with a live count of matches.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "text-diff",
    title: "Text diff",
    summary: "See exactly which lines were added, removed or kept between two texts.",
    category: "text",
    runs: "browser",
  },
  {
    slug: "csv-to-markdown",
    title: "CSV to Markdown table",
    summary: "Paste CSV or TSV and get a clean Markdown table with numbers aligned.",
    category: "data",
    runs: "browser",
  },
  {
    slug: "csv-json",
    title: "CSV ↔ JSON",
    summary: "Turn CSV into an array of objects, or JSON back into CSV.",
    category: "data",
    runs: "browser",
  },
  {
    slug: "json-formatter",
    title: "JSON formatter",
    summary: "Validate, pretty-print or minify JSON, with the error located.",
    category: "data",
    runs: "browser",
  },
  {
    slug: "merge-pdf",
    title: "Merge PDFs",
    summary: "Combine several PDFs into one, in the order you choose.",
    category: "pdf",
    runs: "browser",
  },
  {
    slug: "extract-pdf-pages",
    title: "Extract PDF pages",
    summary: "Keep only the pages you list, such as 1-3, 5, 8-, as a new PDF.",
    category: "pdf",
    runs: "browser",
  },
  {
    slug: "rotate-pdf",
    title: "Rotate PDF pages",
    summary: "Turn every page, or only the ones you list, by 90 or 180 degrees.",
    category: "pdf",
    runs: "browser",
  },
  {
    slug: "images-to-pdf",
    title: "Images to PDF",
    summary: "Put photos and screenshots into one PDF, a page each, on A4 or Letter.",
    category: "pdf",
    runs: "browser",
  },
  {
    slug: "compress-image",
    title: "Compress an image",
    summary: "Make photos smaller as WebP or JPG, and see the size before and after.",
    category: "images",
    runs: "browser",
  },
  {
    slug: "resize-image",
    title: "Resize an image",
    summary: "Set a width, a height or both, with or without keeping proportions.",
    category: "images",
    runs: "browser",
  },
  {
    slug: "convert-image",
    title: "Convert an image",
    summary: "Change between JPG, PNG and WebP without uploading the picture.",
    category: "images",
    runs: "browser",
  },
  {
    slug: "citation-formatter",
    title: "Citation formatter",
    summary: "APA 7 and MLA 9 references for articles, books and web pages.",
    category: "study",
    runs: "browser",
  },
  {
    slug: "pomodoro-timer",
    title: "Pomodoro timer",
    summary: "Focus for 25 minutes, break for 5, with a longer break every fourth round.",
    category: "study",
    runs: "browser",
  },
];

export const toolHref = (tool: Tool) => tool.href ?? `/tools/${tool.slug}`;

export const findTool = (slug: string) => TOOLS.find((tool) => tool.slug === slug && !tool.href);

/**
 * A tool's link-preview card (app/tools/[slug]/opengraph-image.tsx): its
 * title, its neighbours in the same category, and where it runs. The ↔ in a
 * title is spelled out, since the preview's font has no arrows.
 */
export function toolCard(tool: Tool): { first: string; second: string; chips: string[]; points: string[] } {
  const plain = (title: string) => title.replace(/\s*↔\s*/g, " and ");
  const chips = TOOLS.filter((t) => t.category === tool.category && t.slug !== tool.slug)
    .slice(0, 4)
    .map((t) => plain(t.title));
  return {
    first: plain(tool.title),
    second: "Free tool.",
    chips,
    points: ["Free", "No sign-up", tool.runs === "browser" ? "Runs in your browser" : "Uploads never stored"],
  };
}
