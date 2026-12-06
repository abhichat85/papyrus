/**
 * The conversion trace on the docs home page: one real Papyrus Core run,
 * written down as data. Nothing here is computed on the site.
 *
 * How it was produced (Papyrus 0.1.0, `papyrus version`), on a copy of
 * web/public/samples/annual-report.pdf, 2026-12-06:
 *
 *   papyrus convert annual-report.pdf --out out --chunk --ir
 *     → "1 converted · 194 words · 3 chunks · 643 ms" (third run in a row;
 *       the first, with a cold Python start, reported 3213 ms)
 *   papyrus inspect annual-report.pdf
 *     → format pdf, application/pdf, detected via magic (confidence 100%),
 *       blocks heading x7, list x2, page_break x3, paragraph x3, table x1,
 *       meta.pages 3, meta.removed_running_text ['annual report # | confidential']
 *   shasum -a 256 annual-report.pdf, and `source.sha256` in out/annual-report.json
 *     → 4732e901d0d9359c42441b5f7a161a830379e5bba8c2ca1c6af6764d1c7921e8
 *   grep '^#' out/annual-report.md → the seven headings below
 *   out/annual-report.json → the table block: header Metric, FY 2023,
 *     FY 2024, FY 2025; five rows; metadata.page 2
 *
 * If the sample or the engine changes, run the commands again and update
 * these numbers; do not edit them by hand.
 */
export const TRACE = {
  command: "papyrus convert annual-report.pdf --out out --chunk --ir",
  version: "0.1.0",
  file: { name: "annual-report.pdf", bytes: 13_817, size: "13.5 KB", samplePath: "/samples/annual-report.pdf" },
  sha256: "4732e901d0d9359c42441b5f7a161a830379e5bba8c2ca1c6af6764d1c7921e8",
  steps: [
    { step: "detect", value: "pdf · application/pdf", note: "from the file's magic bytes, confidence 100%" },
    { step: "read", value: "3 pages · 13.5 KB", note: "title “Annual Report 2025”, author Office of the CFO" },
    { step: "clean", value: "1 running header removed", note: "repeated across pages; reported as “annual report # | confidential”" },
    { step: "structure", value: "7 headings · 3 paragraphs · 2 lists · 1 table", note: "3 page breaks kept as page anchors", structure: true },
    { step: "table", value: "Metric × FY 2023, FY 2024, FY 2025", note: "5 rows, page 2, written as a pipe table", structure: true },
    { step: "chunk", value: "3 chunks", note: "heading-aware, 1,200-character target, 120 overlap" },
    { step: "write", value: "annual-report.md · .chunks.jsonl · .json", note: "Markdown, chunks and the Document IR" },
    { step: "sha256", value: "4732e901d0d9…", note: "the source's fingerprint, in the frontmatter" },
    { step: "done", value: "194 words in 643 ms", note: "as the CLI reported it, on a laptop" },
  ],
  headings: [
    { depth: 1, text: "Annual Report" },
    { depth: 3, text: "Financial year 2025" },
    { depth: 2, text: "Executive Summary" },
    { depth: 4, text: "Highlights" },
    { depth: 2, text: "Financial Performance" },
    { depth: 4, text: "Risks" },
    { depth: 2, text: "Outlook" },
  ],
} as const;

/** One line per section of the home index; a section not listed here shows without one. */
export const SECTION_BLURBS: Record<string, string> = {
  "Get started": "From install to your first converted file.",
  "Use Papyrus": "Put Papyrus to work in agents, retrieval pipelines and CI.",
  "How it works": "What happens between the file and the Markdown, and what you can rely on.",
  Interfaces: "Every command, function, endpoint and tool.",
  "Papyrus Dev API": "The hosted API: endpoints, keys and limits.",
  More: "Configuration, errors, fixes and the schema.",
};
