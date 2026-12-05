import formats from "../content/formats.json";
import { INSTALL_SHORT } from "./install";
import { HOSTED_FILE_LABEL, HOSTED_PDF_PAGES, LINK_MAX_REDIRECTS, LINK_TIMEOUT_SECONDS } from "./limits";
import { GITHUB, docsSiteUrl } from "./site";

/**
 * The ten /convert/[format] pages. Each one is a key into the support
 * matrix (src/papyrus/formats.json, synced to web/content/), so what a page
 * says a format keeps, and where it stops, is what the engine's own matrix
 * says. No image page: OCR runs locally only (D2).
 */
export type FormatPage = {
  slug: string;
  name: string;
  /** A key into formats.json families. */
  family: string;
  title: string;
  description: string;
  extensions: string[];
  /** /samples/…, written by scripts/make_samples.py. */
  sample?: string;
  mode: "file" | "link";
};

export type Family = (typeof formats.families)[number];
export type Example = { before: string; after: string };

export const FORMAT_PAGES: FormatPage[] = [
  {
    slug: "pdf",
    name: "PDF",
    family: "PDF (digital)",
    title: "PDF to Markdown converter, with tables and headings kept | Papyrus",
    description:
      "Convert a PDF to clean Markdown with its headings, tables, columns and page anchors. Free, no sign-up, no LLM, and uploads are never stored.",
    extensions: [".pdf"],
    sample: "/samples/annual-report.pdf",
    mode: "file",
  },
  {
    slug: "word",
    name: "Word",
    family: "Word (DOCX)",
    title: "Word to Markdown converter for DOCX files | Papyrus",
    description:
      "Convert a Word document to Markdown with its headings, nested lists, merged-cell tables and tracked changes accepted. Free, no LLM, uploads never stored.",
    extensions: [".docx", ".docm"],
    sample: "/samples/quarterly-review.docx",
    mode: "file",
  },
  {
    slug: "excel",
    name: "Excel",
    family: "Spreadsheets (XLSX, CSV, TSV)",
    title: "Excel to Markdown converter: every sheet as a table | Papyrus",
    description:
      "Convert an Excel workbook to Markdown tables, one per sheet, with displayed or stored values and merged cells kept. Free, no LLM, uploads never stored.",
    extensions: [".xlsx", ".xlsm"],
    sample: "/samples/revenue-model.xlsx",
    mode: "file",
  },
  {
    slug: "powerpoint",
    name: "PowerPoint",
    family: "PowerPoint (PPTX)",
    title: "PowerPoint to Markdown converter, speaker notes included | Papyrus",
    description:
      "Convert a PowerPoint deck to Markdown: slides in reading order, their tables, and the speaker notes. Free, no sign-up, no LLM, and uploads are never stored.",
    extensions: [".pptx", ".pptm"],
    sample: "/samples/launch-deck.pptx",
    mode: "file",
  },
  {
    slug: "html",
    name: "HTML",
    family: "HTML and web pages",
    title: "HTML to Markdown converter that drops the page furniture | Papyrus",
    description:
      "Convert an HTML file to Markdown. Navigation, headers, footers, scripts and forms are dropped; headings, lists and tables are kept. Free, no LLM.",
    extensions: [".html", ".htm", ".xhtml"],
    sample: "/samples/sample.html",
    mode: "file",
  },
  {
    slug: "website",
    name: "Website",
    family: "HTML and web pages",
    title: "Website to Markdown: convert any public page by its link | Papyrus",
    description:
      "Paste a public link to turn a web page, or a PDF or Word file online, into clean Markdown. Free, no sign-up, no LLM. Results are cached for 24 hours.",
    extensions: [".html", ".htm"],
    mode: "link",
  },
  {
    slug: "csv",
    name: "CSV",
    family: "Spreadsheets (XLSX, CSV, TSV)",
    title: "CSV to Markdown table converter, TSV too | Papyrus",
    description:
      "Convert a CSV or TSV file to a Markdown table with its header row and numbers right-aligned. Free, no sign-up, no LLM, and uploads are never stored.",
    extensions: [".csv", ".tsv", ".tab"],
    sample: "/samples/sample.csv",
    mode: "file",
  },
  {
    slug: "json",
    name: "JSON",
    family: "Data (JSON, JSONL, XML)",
    title: "JSON to Markdown converter: records become tables | Papyrus",
    description:
      "Convert JSON or JSONL to readable Markdown: uniform records become tables, nested objects become headings and key/value lists. Free, no LLM.",
    extensions: [".json", ".jsonl", ".ndjson"],
    sample: "/samples/sample.json",
    mode: "file",
  },
  {
    slug: "epub",
    name: "EPUB",
    family: "EPUB",
    title: "EPUB to Markdown converter, chapters in reading order | Papyrus",
    description:
      "Convert an EPUB book to Markdown, chapter by chapter in reading order, with its headings and tables. Free, no sign-up, no LLM, and uploads are never stored.",
    extensions: [".epub"],
    sample: "/samples/sample.epub",
    mode: "file",
  },
  {
    slug: "chatgpt-claude",
    name: "ChatGPT and Claude",
    family: "PDF (digital)",
    title: "Markdown for ChatGPT and Claude: convert any file first | Papyrus",
    description:
      "Turn a PDF, Word file, deck or spreadsheet into Markdown that ChatGPT and Claude read properly, tables included. Copy it in one click. Free, no LLM.",
    extensions: [".pdf", ".docx", ".pptx", ".xlsx"],
    mode: "file",
  },
];

export function findFormatPage(slug: string): FormatPage | undefined {
  return FORMAT_PAGES.find((page) => page.slug === slug);
}

export function familyNamed(name: string): Family {
  const family = formats.families.find((f) => f.family === name);
  if (!family) throw new Error(`No family "${name}" in formats.json`);
  return family;
}

export function familyOf(page: FormatPage): Family {
  return familyNamed(page.family);
}

/**
 * The families whose limits a page lists. A format page lists its own; the
 * any-file page lists every family the hosted converter takes.
 */
export function limitFamiliesFor(page: FormatPage): Family[] {
  if (page.slug !== "chatgpt-claude") return [familyOf(page)];
  return formats.families.filter((f) => f.status === "supported" && f.limits);
}

/**
 * The "On this site" limit a format page states beside the engine's own:
 * the hosted converter's file ceiling, its PDF page cap where PDFs come in,
 * and for the link page the fetch limits that apply to a link.
 */
export function hostedLimitsFor(page: FormatPage): string {
  const pdfPages = `the first ${HOSTED_PDF_PAGES} pages of a PDF`;
  if (page.mode === "link") {
    return `public addresses only, fetched within ${LINK_TIMEOUT_SECONDS} seconds through at most ${LINK_MAX_REDIRECTS} redirects; the document can be up to ${HOSTED_FILE_LABEL}, and a linked PDF converts its first ${HOSTED_PDF_PAGES} pages.`;
  }
  if (page.slug === "pdf") return `${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages.`;
  if (page.slug === "chatgpt-claude") return `${HOSTED_FILE_LABEL} per file, and ${pdfPages}.`;
  return `${HOSTED_FILE_LABEL} per file.`;
}

/**
 * The site's limit for one family of the support matrix, beside Papyrus
 * Core's: null where the site does not take the format (scans and images
 * need local OCR; legacy Office and audio are not converted).
 */
export function hostedLimitForFamily(family: Family): string | null {
  if (family.status !== "supported") return null;
  return family.family === "PDF (digital)"
    ? `${HOSTED_FILE_LABEL} per file and the first ${HOSTED_PDF_PAGES} pages.`
    : `${HOSTED_FILE_LABEL} per file.`;
}

/**
 * A family's limit in Papyrus Core on your own machine: the matrix text, or
 * its "Locally:" part when the matrix states hosted and local limits together.
 */
export function localLimitsOf(family: Family): string {
  const local = /Locally:\s*(.+)$/.exec(family.limits);
  return local ? local[1] : family.limits;
}

/** What each page's example is, as a noun: "A Word document in, Markdown out." */
const EXAMPLE_NOUN: Record<string, string> = {
  pdf: "A PDF",
  word: "A Word document",
  excel: "An Excel workbook",
  powerpoint: "A PowerPoint deck",
  html: "An HTML page",
  website: "A web page",
  csv: "A CSV file",
  json: "A JSON file",
  epub: "An EPUB",
  "chatgpt-claude": "A PDF",
};

/** The example's title. The borrowed examples say what they really are (a web page, a PDF). */
export function exampleTitleFor(page: FormatPage): string {
  return `${EXAMPLE_NOUN[page.slug] ?? "A file"} in, Markdown out.`;
}

/** The page's one h1. */
export function headingFor(page: FormatPage): string {
  return page.slug === "chatgpt-claude" ? "Markdown for ChatGPT and Claude" : `${page.name} to Markdown`;
}

/** What the converter is preset with: the format's name and its sample first. The any-file page takes none. */
export function presetFor(page: FormatPage): { label: string; sample?: { label: string; path: string } } | undefined {
  if (page.mode !== "file" || page.slug === "chatgpt-claude") return undefined;
  return {
    label: page.name,
    ...(page.sample ? { sample: { label: page.sample.split("/").pop()!, path: page.sample } } : {}),
  };
}

/** The pages without a sample of their own borrow one: a link page shows the HTML example, the any-file page the PDF one. */
const BORROWS: Record<string, string> = { website: "html", "chatgpt-claude": "pdf" };

export function exampleFor(page: FormatPage, examples: Record<string, Example>): Example | undefined {
  return examples[BORROWS[page.slug] ?? page.slug];
}

/** The sample file an example was made from. */
export function exampleSampleFor(page: FormatPage): string | undefined {
  return findFormatPage(BORROWS[page.slug] ?? page.slug)?.sample?.split("/").pop();
}

/**
 * A docs page: on the docs site once NEXT_PUBLIC_DOCS_URL is set, and the
 * same page's Markdown on GitHub until then (as lib/llms.ts does).
 */
export function docsPage(
  page: "formats" | "quickstart" | "cli" | "output" | "mcp" | "security",
  docsUrl: string | undefined,
): string {
  const docs = docsSiteUrl(docsUrl);
  return docs ? `${docs}/${page}` : `${GITHUB}/blob/main/docs/${page}.md`;
}

/** The example file each page's command converts once Papyrus Core is installed. */
const COMMAND_FILE: Record<string, string> = {
  pdf: "report.pdf",
  word: "report.docx",
  excel: "model.xlsx",
  powerpoint: "deck.pptx",
  html: "page.html",
  csv: "export.csv",
  json: "data.json",
  epub: "book.epub",
  "chatgpt-claude": "report.pdf",
};

export type RunStep = { label: string; command: string };

/**
 * The page's "Run it yourself" commands. `papyrus convert` takes paths,
 * never URLs, so the link page asks the site for plain Markdown (the link
 * trick's ?format=md mode) or downloads the page first and converts the file.
 */
export function runStepsFor(page: FormatPage, siteUrl: string): RunStep[] {
  if (page.mode === "link") {
    const link = "https://example.com/article";
    return [
      { label: "Plain Markdown from this site, no install", command: `curl -L "${siteUrl}/${link}?format=md"` },
      { label: "Or on your own machine: install Papyrus Core", command: INSTALL_SHORT },
      { label: "Download the page", command: `curl -L -o page.html ${link}` },
      { label: "Convert the file", command: "papyrus convert page.html -o out/" },
    ];
  }
  return [
    { label: "Install Papyrus Core", command: INSTALL_SHORT },
    { label: "Convert a file", command: `papyrus convert ${COMMAND_FILE[page.slug] ?? "report.pdf"} -o out/` },
  ];
}

/** Statuses as the matrix names them, in the words the README's table uses. */
export const STATUS_LABEL: Record<string, string> = {
  supported: "Supported",
  local_only: "Local only, with OCR",
  detected_only: "Detected, not converted",
  not_supported: "Not in 1.0",
};

/** The format page that covers a family, if there is one. */
export function pagesForFamily(name: string): FormatPage[] {
  return FORMAT_PAGES.filter((page) => page.family === name && page.slug !== "chatgpt-claude");
}

export { formats };
