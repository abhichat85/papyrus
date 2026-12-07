/**
 * Every factual claim the homepage makes, each with the page that proves
 * it. The page renders claims from this list (as links, `data-claim={id}`),
 * never as loose strings, so a claim cannot appear without its evidence.
 *
 * Benchmark numbers come from bench/RESULTS.md (synced to web/content/);
 * claims.test.ts reads that file and fails when a number here drifts from it.
 */
import { docsPage } from "./format-pages";
import { LINK_CACHE_HOURS } from "./server/convert-link";

export type Claim = {
  id: string;
  /** The claim, as one standalone line. */
  text: string;
  /** Its evidence: /benchmark, /formats, /privacy, /pricing, or a docs page. */
  href: string;
  /** A benchmark claim's headline number, shown large. */
  figure?: string;
  /** What reads after the figure, with the numbers it rests on. */
  detail?: string;
};

export function buildClaims(docsUrl: string | undefined): Claim[] {
  return [
    // The hero's chips.
    { id: "free", text: "Free and open source, no sign-up", href: "/pricing#plan-cloud" },
    { id: "no-llm", text: "No LLM in the path", href: "/privacy#short" },
    { id: "same-output", text: "Same file, same output", href: docsPage("quickstart", docsUrl) },
    // The proof: three numbers from the benchmark.
    {
      id: "speed",
      text: "Fastest median time per document of all tools tested",
      href: "/benchmark#results",
      figure: "0.02 s",
      detail: "Papyrus has the fastest median time per document of every tool in the benchmark: 0.02 s on a CPU runner, against MarkItDown 0.13 s, Docling 0.16 s, Marker 1.96 s and MinerU 22.19 s. GitHub gave each tool's job its own machine, so each job also ran Papyrus on that same machine: there, every other tool was slower than Papyrus per document.",
    },
    {
      id: "pdf-text",
      text: "Keeps more of a PDF's words than MarkItDown or Docling",
      href: "/benchmark#results",
      figure: "98%",
      detail: "of the words in those PDFs kept, the most of the three tools. MarkItDown kept 71%, Docling 84% (6 of 7 converted).",
    },
    {
      id: "pdf-headings",
      text: "Finds every heading in the benchmark's PDFs",
      href: "/benchmark#results",
      figure: "100%",
      detail: "of their headings found. MarkItDown found none; Docling found them all in the 6 of 7 PDFs it converted.",
    },
    // Structure.
    { id: "formats", text: "What each format keeps, and where it stops", href: "/formats" },
    // Privacy.
    { id: "uploads", text: "Uploads are never stored. They are converted in memory and let go.", href: "/privacy#uploads" },
    {
      id: "links",
      text: `A public link's conversion is cached for ${LINK_CACHE_HOURS} hours, so a widely shared link converts once.`,
      href: "/privacy#links",
    },
    { id: "local", text: "Run it on your own machine, and no document leaves it.", href: "/privacy#local" },
    { id: "limits", text: "File size, page, row, archive and time limits are yours to set, with an environment variable.", href: docsPage("security", docsUrl) },
    // The developer section.
    { id: "mcp-tools", text: "Your agent gets five tools, and long documents come back in pages.", href: docsPage("mcp", docsUrl) },
  ];
}

export const CLAIMS: Claim[] = buildClaims(process.env.NEXT_PUBLIC_DOCS_URL);

export function claim(id: string): Claim {
  const found = CLAIMS.find((c) => c.id === id);
  if (!found) throw new Error(`No claim "${id}" in lib/claims.ts`);
  return found;
}
