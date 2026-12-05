import Link from "next/link";
import CardModel from "@/components/CardModel";
import CommandPanel, { type Step } from "@/components/CommandPanel";
import CopyButton from "@/components/CopyButton";
import Converter from "@/components/Converter";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import GithubMark from "@/components/GithubMark";
import Ico, { type IconName } from "@/components/Ico";
import { claim, type Claim } from "@/lib/claims";
import { STATUS_LABEL, formats } from "@/lib/format-pages";
import { AGENT_PROMPT, INSTALL_API, INSTALL_SHORT, MCP_ADD } from "@/lib/install";
import { LINK_CACHE_HOURS } from "@/lib/server/convert-link";
import { HOSTED_FILE_LABEL, HOSTED_PDF_PAGES } from "@/lib/limits";
import { BENCHMARK_URL, CONVERT_HREF, GITHUB } from "@/lib/site";

/** The hero's chips: each a claim, each a link to its evidence. */
const HERO_CLAIMS: [string, IconName][] = [
  ["free", "free"],
  ["no-llm", "noLlm"],
  ["same-output", "repeatable"],
  ["speed", "benchmark"],
];

/** The benchmark's three numbers, each with a plain label. */
const PROOF: [string, IconName, string][] = [
  ["speed", "benchmark", "Speed on PDFs"],
  ["pdf-text", "flatText", "Words kept"],
  ["pdf-headings", "structure", "Headings found"],
];

const PRIVACY: [string, IconName][] = [
  ["uploads", "upload"],
  ["links", "link"],
  ["local", "local"],
  ["limits", "key"],
];

/** A support-matrix family's mark, by its first format. */
const FAMILY_ICONS: Record<string, IconName> = {
  pdf: "pdf",
  docx: "docx",
  pptx: "pptx",
  xlsx: "xlsx",
  html: "html",
  text: "code",
  json: "json",
  epub: "epub",
  eml: "eml",
  ipynb: "ipynb",
  rtf: "rtf",
  zip: "zip",
  image: "image",
};

/** What converts, straight from the support matrix /formats renders. */
const FAMILIES = formats.families.filter((family) => family.status === "supported" || family.status === "local_only");

const familyIcon = (family: (typeof FAMILIES)[number]): IconName =>
  family.status === "local_only" && family.formats[0] === "pdf" ? "scan" : (FAMILY_ICONS[family.formats[0] ?? ""] ?? "formats");

const STEPS: Step[] = [
  {
    id: "cli",
    name: "Command line",
    line: "One file or a whole folder, from your terminal.",
    command: `${INSTALL_SHORT} && papyrus convert report.pdf`,
    shows: `$ ${INSTALL_SHORT}
$ papyrus convert report.pdf
$ papyrus convert docs/ -o out/ -r

---
title: Annual Report 2025
source: {filename: report.pdf, format: pdf}
---

# Annual Report 2025

## Executive Summary

| Metric  |   2024 |   2025 |
| ------- | -----: | -----: |
| Revenue | $10.0M | $14.1M |`,
  },
  {
    id: "python",
    name: "Python",
    line: "Call it from your code, and get the structure back too.",
    command: `from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True))
print(result.markdown)`,
    shows: `from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True))

result.markdown          # the Markdown, as a string
result.document.blocks   # headings, tables, lists, code
result.chunks            # pieces with their heading and page
result.write("out/")     # .md, chunks.jsonl and assets/`,
  },
  {
    id: "http",
    name: "API",
    line: "Run the HTTP API yourself and call it from any language.",
    command: "curl -F file=@report.pdf http://localhost:8787/v1/convert",
    shows: `$ ${INSTALL_API}
$ papyrus serve --port 8787
$ curl -F file=@report.pdf http://localhost:8787/v1/convert

{
  "markdown": "# Annual Report 2025\\n\\n## Executive Summary…",
  "format": "pdf",
  "sha256": "9f2a…",
  "warnings": []
}`,
  },
  {
    id: "mcp",
    name: "MCP server",
    line: "Let Claude, Cursor or any MCP host read your documents.",
    command: MCP_ADD,
    shows: `$ ${MCP_ADD}

Five tools for your agent:
  inspect_document      what is this file, and how big?
  convert_document      read it as Markdown
  convert_to_file       write Markdown next to it
  convert_to_chunks     pieces for a retrieval index
  list_supported_formats

Long documents come back in pages, with the next call
printed at the end, so a 300-page report never fills
the context window.`,
  },
  {
    id: "docker",
    name: "Docker",
    line: "The API and this site, next to the files they read.",
    command: "docker compose up",
    shows: `$ git clone ${GITHUB}
$ cd papyrus && docker compose up

engine  → http://localhost:8787   (HTTP API, /docs)
web     → http://localhost:3473   (this site, locally)

$ curl -F file=@report.pdf http://localhost:8787/v1/convert`,
  },
];

/** A claim as the page shows it: the text, as a link to its evidence. */
function ClaimLink({ c, icon, className }: { c: Claim; icon?: IconName; className?: string }) {
  return (
    <a data-claim={c.id} href={c.href} className={className}>
      {icon ? <Ico name={icon} /> : null}
      {c.text}
    </a>
  );
}

export default function Home() {
  return (
    <>
      <SiteNav />

      <header className="hero shell" id="top">
        <div className="hero-copy">
          <h1 className="display">
            Any file.
            <span className="answer">Agent-ready Markdown.</span>
          </h1>
          <p className="lede">
            Turn PDF, Word, PowerPoint and Excel files into clean Markdown with headings and tables kept. Fast with no
            GPU and no LLM, the same output every time, and one line to add to your coding agent.
          </p>
          <div className="hero-actions">
            <a className="btn" href="#convert">
              <Ico name="upload" />
              Convert a file
            </a>
            <a className="btn btn--ghost" href={GITHUB}>
              <GithubMark />
              Explore on GitHub
            </a>
          </div>
          <ul className="hero-claims">
            {HERO_CLAIMS.map(([id, icon]) => (
              <li key={id}>
                <ClaimLink c={claim(id)} icon={icon} />
              </li>
            ))}
          </ul>
        </div>

        <div className="hero-model">
          <CardModel />
        </div>

        <div className="hero-converter" id="convert">
          <Converter />
        </div>
      </header>

      <section className="trio-band" aria-label="Papyrus products">
        <div className="shell trio">
          <Link className="trio-item" href="/cloud">
            <span className="trio-name">
              <Ico name="cloud" />
              Papyrus Cloud
            </span>
            <span className="trio-line">This converter, the link trick and free tools, in your browser. Uploads are never stored.</span>
            <span className="trio-go">
              Use it free
              <Ico name="next" />
            </span>
          </Link>
          <Link className="trio-item" href="/core">
            <span className="trio-name">
              <Ico name="core" />
              Papyrus Core
            </span>
            <span className="trio-line">The open-source engine for your own machine: a command, a Python import, Docker, or your coding agent.</span>
            <span className="trio-go">
              Install it
              <Ico name="next" />
            </span>
          </Link>
          <Link className="trio-item" href="/dev">
            <span className="trio-name">
              <Ico name="dev" />
              Papyrus Dev
            </span>
            <span className="trio-line">The same engine as a hosted API, for when you&apos;d rather not run it. Private beta, request access.</span>
            <span className="trio-go">
              Join the beta
              <Ico name="next" />
            </span>
          </Link>
        </div>
      </section>

      <section id="proof" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="benchmark" />
            Measured
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>Measured against the tools people compare it to.</h2>
              <p className="lede">
                Real public documents through Papyrus, MarkItDown and Docling, scored against the source files
                themselves, never against any tool&rsquo;s output.
              </p>
            </div>

            <ul className="proof">
              {PROOF.map(([id, icon, label]) => {
                const c = claim(id);
                return (
                  <li key={id}>
                    <a className="proof-item" data-claim={c.id} href={c.href}>
                      <span className="proof-key">
                        <Ico name={icon} />
                        {label}
                      </span>
                      <span className="proof-figure">{c.figure}</span>
                      <span className="proof-detail">{c.detail}</span>
                    </a>
                  </li>
                );
              })}
            </ul>

            <p className="proof-more">
              <Link className="text-link with-ico" href={BENCHMARK_URL}>
                Read the whole benchmark, including where Papyrus loses
                <Ico name="next" />
              </Link>
            </p>
          </div>
        </div>
      </section>

      <section id="developers">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="cli" />
            For developers
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>One engine. Five ways in.</h2>
              <p className="lede">
                Papyrus Core is the engine behind this page. Call it however you work: the same file gives the same
                Markdown every way.
              </p>
            </div>

            <CommandPanel steps={STEPS} label="Ways to run Papyrus Core" />

            <div className="dev-foot">
              <CopyButton
                text={AGENT_PROMPT}
                label="Set up with your coding agent"
                icon="agents"
                copied="Prompt copied — paste it to your agent"
                className="btn btn--ghost btn--small"
              />
              <ClaimLink c={claim("mcp-tools")} icon="mcp" className="text-link with-ico" />
            </div>
          </div>
        </div>
      </section>

      <section id="structure" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="compare" />
            The argument
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>Text extraction gets the words and loses the meaning.</h2>
              <p className="lede">
                Below is one page of a financial report. On the left, what a text-extraction call returns. On the right,
                what Papyrus returns. The words are nearly the same. Only one of them can answer &ldquo;what was EBITDA
                in 2025?&rdquo;
              </p>
            </div>

            <div className="compare" id="why">
              <div className="compare-loss">
                <h3>
                  <Ico name="flatText" />
                  Extracted text
                </h3>
                <pre tabIndex={0} className="loss">
{`Annual Report 2025 | Confidential      `}<s>← on every page</s>{`

Executive Summary                       `}<s>← was a heading</s>{`
Revenue grew 41% year over year, ahead
of the conservative plan set at the
start of the period.                    `}<s>← lines, not a paragraph</s>{`

Metric 2024 2025 Revenue 10.0M 14.1M
EBITDA 0.9M 2.1M                        `}<s>← was a table</s>{`

3                                       `}<s>← page number</s>
                </pre>
              </div>
              <div className="compare-kept">
                <h3>
                  <Ico name="structure" />
                  Papyrus
                </h3>
                <pre tabIndex={0}>
<span className="fm">{`---
source: {filename: report.pdf, sha256: 9f2a…}
document: {pages: 48, author: Finance}
---`}</span>{`
`}<span className="anchor">{`<!-- papyrus:page 3 -->`}</span>{`

`}<span className="h">## Executive Summary</span>{`

Revenue grew 41% year over year, ahead of the
conservative plan set at the start of the period.

`}<span className="tbl">{`| Metric  |  2024 |  2025 |
| ---     |  ---: |  ---: |
| Revenue | 10.0M | 14.1M |
| EBITDA  |  0.9M |  2.1M |`}</span>
                </pre>
              </div>
            </div>

            <div className="structure-formats" id="formats">
              <h3 className="structure-title">
                <Ico name="coverage" />
                What each format keeps
              </h3>
              <table className="ledger">
                <thead>
                  <tr>
                    <th className="ledger-key">Format</th>
                    <th>Kept</th>
                  </tr>
                </thead>
                <tbody>
                  {FAMILIES.map((family) => (
                    <tr key={family.family}>
                      <td>
                        <span className="with-ico">
                          <Ico name={familyIcon(family)} />
                          {family.family}
                        </span>
                      </td>
                      <td>
                        {family.status === "local_only" ? `${STATUS_LABEL.local_only}. ` : ""}
                        {family.notes}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="ledger-note">
                <ClaimLink c={claim("formats")} icon="next" className="text-link with-ico" />
              </p>
            </div>
          </div>
        </div>
      </section>

      <section id="local">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="privacy" />
            Your files
          </p>
          <div className="sheet-body close-grid">
            <div>
              <h2>Your documents stay yours.</h2>
              <p className="lede local-lede">
                Each statement here links to the page that proves it, and that page names the code behind it.
              </p>
            </div>
            <ul className="claim-list">
              {PRIVACY.map(([id, icon]) => (
                <li key={id}>
                  <ClaimLink c={claim(id)} icon={icon} />
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section id="faq" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="question" />
            Straight answers
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>The questions people actually ask.</h2>
            </div>

            <div className="faq">
              <div>
                <h3>
                  <Ico name="free" />
                  Is it really free?
                </h3>
                <p>
                  Yes. The converter on this page needs no account: files up to {HOSTED_FILE_LABEL}, and the first{" "}
                  {HOSTED_PDF_PAGES} pages of a PDF. Papyrus Core is open source under Apache-2.0, and on your own machine the limits are yours.
                  See <Link href="/pricing">pricing</Link>.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="noLlm" />
                  Does it use an LLM?
                </h3>
                <p>
                  No. No LLM runs during conversion, so your document is never sent to one, and the same file always
                  gives the same Markdown. PDF tables are found with a small layout model that runs locally.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="privacy" />
                  What happens to my files?
                </h3>
                <p>
                  Uploads are never stored: the file is converted in memory and let go. A public link you convert is
                  cached for {LINK_CACHE_HOURS} hours so a popular link converts once. The details are on the{" "}
                  <Link href="/privacy">privacy page</Link>.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="scan" />
                  What about scanned PDFs and photos?
                </h3>
                <p>
                  Papyrus reads digital documents. Scanned pages and images need OCR, which runs only on your own
                  machine; the converter here says so rather than handing back a confident blank.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="compare" />
                  How is this different from copying the text out?
                </h3>
                <p>
                  Copying gives you the words. Papyrus keeps how they were arranged: heading levels, table rows and
                  columns, reading order and page numbers. That is what lets a model answer a question about the
                  document instead of guessing.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="formats" />
                  What won&apos;t it convert?
                </h3>
                <p>
                  Old Office files (.doc, .xls, .ppt) are recognised and refused with a note to save them in the newer
                  format first. Audio and video are not in 1.0. The <Link href="/formats">formats page</Link> lists
                  every limit.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="start">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="upload" />
            Start
          </p>
          <div className="sheet-body">
            <h2 className="close-title">Try it on a file you have.</h2>
            <p className="lede start-lede">
              Drop a PDF, a deck or a spreadsheet into the converter at the top of this page and read what comes back.
            </p>
            <div className="actions">
              <a className="btn btn--large" href="#convert">
                <Ico name="upload" />
                Convert a file
              </a>
              <a className="btn btn--ghost btn--large" href={GITHUB}>
                <GithubMark />
                Explore on GitHub
              </a>
            </div>
            <p className="start-more">
              <Link className="text-link" href={CONVERT_HREF}>
                Or open the full-page converter for a whole batch
              </Link>
            </p>
          </div>
        </div>
      </section>

      <SiteFooter />
    </>
  );
}
