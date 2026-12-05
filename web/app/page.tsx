import Link from "next/link";
import CardModel from "@/components/CardModel";
import CopyButton from "@/components/CopyButton";
import Converter from "@/components/Converter";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import StageObject from "@/components/StageObject";
import GithubMark from "@/components/GithubMark";
import { AGENT_PROMPT } from "@/lib/install";
import Ico, { type IconName } from "@/components/Ico";

const FORMATS: [string, IconName, string][] = [
  ["pdf", "pdf", "Outline, font-ranked headings, geometric tables, running headers dropped"],
  ["docx", "docx", "Styles, true document order, list nesting, hyperlinks, inline emphasis"],
  ["pptx", "pptx", "Slides as sections, reading order, speaker notes, chart source data"],
  ["xlsx", "xlsx", "Every sheet, number formats honoured, regions split on blank rows"],
  ["html · xml", "html", "DOM walk — headings, nested lists, tables, fenced code, links"],
  ["epub", "epub", "Chapters in spine order, Dublin Core metadata"],
  ["csv · tsv", "csv", "Delimiter sniffed, header row detected, numeric columns aligned"],
  ["json · jsonl", "json", "Arrays of objects become tables; nesting becomes headings"],
  ["ipynb", "ipynb", "Cells, outputs, errors and plots"],
  ["eml", "eml", "Headers, preferred body part, attachment manifest"],
  ["rtf", "rtf", "Text and emphasis recovered without a dependency"],
  ["zip", "zip", "Every member converted, recursively, with the bombs refused"],
  ["images", "image", "Metadata, and a text layer when OCR is enabled"],
  ["code · text · md", "code", "Fenced with the right language; Markdown passes through"],
];

const STAGES = [
  {
    key: "bytes",
    title: "Detect",
    body: "Magic bytes decide, not the filename. A PDF renamed .docx is still a PDF.",
  },
  {
    key: "parse",
    title: "Parse",
    body: "One parser per format, each about 150 lines. None of them writes Markdown.",
  },
  {
    key: "ir",
    title: "Document IR",
    body: "Headings, lists, tables, code, images, page anchors. The contract everything meets.",
    accent: true,
  },
  {
    key: "render",
    title: "Render",
    body: "CommonMark plus GFM tables. If the output is wrong, the bug is in a parser.",
  },
  {
    key: "chunk",
    title: "Chunk",
    body: "Split on headings, never mid-table. Each chunk carries its section path and page.",
  },
];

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
            Every agent, index and eval starts with the same unglamorous problem: the knowledge is
            locked in files, and models read text. Papyrus is the layer in between — and it keeps
            the structure that makes the text worth reading.
          </p>
          <ul className="hero-note">
            <li><Ico name="formats" />22 formats</li>
            <li><Ico name="noLlm" />No LLM in the path</li>
            <li><Ico name="local" />Runs on your machine</li>
          </ul>
          <div className="hero-agent">
            <CopyButton
              text={AGENT_PROMPT}
              label="Set up with your coding agent"
              icon="agents"
              copied="Prompt copied — paste it to your agent"
              className="btn btn--ghost btn--small"
            />
          </div>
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
            <span className="trio-line">The open-source engine for your own machine: CLI, Python, MCP server, Docker.</span>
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
            <span className="trio-line">The same engine as a hosted API, for when you&apos;d rather not run it.</span>
            <span className="trio-go">
              Join the beta
              <Ico name="next" />
            </span>
          </Link>
        </div>
      </section>

      <section id="mcp" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="mcp" />
            One line
          </p>
          <div className="sheet-body mcp-grid">
            <div>
              <h2>Give your agent eyes on any file.</h2>
              <p className="lede">
                Your agent can already read <code>.txt</code> and <code>.md</code>. It cannot read
                the PDF, the deck, or the spreadsheet — those are opaque binaries, and the usual
                workaround is a shell pipeline it reinvents every session.
              </p>
              <p className="lede">
                Papyrus ships an MCP server. Five tools, shaped around the context window rather
                than around the Python API: a 300-page report paginates instead of swallowing the
                conversation, and <code>inspect_document</code> tells the model what reading a file
                would cost before it spends the tokens.
              </p>
            </div>

            <div className="slab-card">
              <div className="slab-bar">
                <span className="slab-label">
                  <Ico name="install" />
                  Install
                </span>
              </div>
              <pre tabIndex={0}>
<span className="cm"># Claude Code</span>{`
claude mcp add papyrus -- papyrus-mcp

`}<span className="cm"># or any MCP host, in its config</span>{`
{
  `}<span className="st">&quot;papyrus&quot;</span>{`: { `}<span className="st">&quot;command&quot;</span>{`: `}<span className="st">&quot;papyrus-mcp&quot;</span>{` }
}`}
              </pre>
              <table className="ledger ledger--inset">
                <tbody>
                  <tr><td>inspect_document</td><td>what is this, and what would reading it cost?</td></tr>
                  <tr><td>convert_document</td><td>read it as Markdown, paginated</td></tr>
                  <tr><td>convert_to_file</td><td>write to disk, spend almost no context</td></tr>
                  <tr><td>convert_to_chunks</td><td>retrieval chunks with page citations</td></tr>
                  <tr><td>list_supported_formats</td><td>everything it can read</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <section id="why">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="compare" />
            The argument
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>Text extraction gets the words and loses the meaning.</h2>
              <p className="lede">
                Below is one page of a financial report. On the left, what a text-extraction call
                returns. On the right, what Papyrus returns. The words are nearly the same. Only one
                of them can answer &ldquo;what was EBITDA in 2025?&rdquo;
              </p>
            </div>

            <div className="compare">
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
          </div>
        </div>
      </section>

      <section id="pipeline" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="pipeline" />
            How it works
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>One contract in the middle.</h2>
              <p className="lede">
                Parsers never emit Markdown. Renderers never parse files. Everything meets at the
                Document IR — which is why adding a format is one self-contained file, and why the
                same engine can target something other than Markdown tomorrow.
              </p>
            </div>

            <ol className="pipeline">
              {STAGES.map((stage) => (
                <li key={stage.key} className={`stage${stage.accent ? " stage--ir" : ""}`}>
                  <StageObject stage={stage.key} />
                  <h3>{stage.title}</h3>
                  <p>{stage.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      <section id="formats">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="coverage" />
            Coverage
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>What each format actually keeps.</h2>
            </div>

            <table className="ledger">
              <thead>
                <tr>
                  <th className="ledger-key">Format</th>
                  <th>Recovered</th>
                </tr>
              </thead>
              <tbody>
                {FORMATS.map(([name, icon, kept]) => (
                  <tr key={name}>
                    <td>
                      <span className="with-ico">
                        <Ico name={icon} />
                        {name}
                      </span>
                    </td>
                    <td>{kept}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section id="use" data-ground="sunk">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="cli" />
            Four ways in
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>A command, an import, an endpoint, or a tool call.</h2>
            </div>

            <div className="ways">
              <div className="slab-card">
                <div className="slab-bar">
                  <span className="slab-label">
                  <Ico name="cli" />
                  Command line
                </span>
                </div>
                <pre tabIndex={0}>
<span className="cm"># one file, or a whole tree</span>{`
`}<span className="kw">papyrus</span>{` convert report.pdf
`}<span className="kw">papyrus</span>{` convert docs/ -o out/ -r

`}<span className="cm"># + chunks.jsonl for your index</span>{`
`}<span className="kw">papyrus</span>{` convert report.pdf --chunk

`}<span className="cm"># what is this file, and why</span>{`
`}<span className="kw">papyrus</span>{` inspect weird.bin`}
                </pre>
              </div>

              <div className="slab-card">
                <div className="slab-bar">
                  <span className="slab-label">
                  <Ico name="python" />
                  Python
                </span>
                </div>
                <pre tabIndex={0}>
<span className="kw">from</span>{` papyrus `}<span className="kw">import</span>{` convert, ConvertOptions

result = convert(
    `}<span className="st">&quot;report.pdf&quot;</span>{`,
    ConvertOptions(chunk=`}<span className="kw">True</span>{`),
)

result.markdown          `}<span className="cm"># str</span>{`
result.document.blocks   `}<span className="cm"># the IR</span>{`
result.chunks            `}<span className="cm"># with citations</span>{`
result.write(`}<span className="st">&quot;out/&quot;</span>{`)      `}<span className="cm"># bundle</span>
                </pre>
              </div>

              <div className="slab-card">
                <div className="slab-bar">
                  <span className="slab-label">
                  <Ico name="http" />
                  HTTP
                </span>
                </div>
                <pre tabIndex={0}>
<span className="kw">papyrus</span>{` serve --port 8787

curl -F file=@report.pdf \\
  localhost:8787/v1/convert

`}<span className="cm"># POST /v1/convert   markdown | bundle</span>{`
`}<span className="cm"># POST /v1/chunk     embedding-ready</span>{`
`}<span className="cm"># POST /v1/compare   before and after</span>{`
`}<span className="cm"># POST /v1/detect    identify only</span>{`
`}<span className="cm"># GET  /v1/formats   what is supported</span>
                </pre>
              </div>

              <div className="slab-card">
                <div className="slab-bar">
                  <span className="slab-label">
                  <Ico name="mcp" />
                  MCP
                </span>
                </div>
                <pre tabIndex={0}>
<span className="kw">claude</span>{` mcp add papyrus -- papyrus-mcp

`}<span className="cm"># then, in the conversation:</span>{`
`}<span className="st">&quot;Read Q3-board-deck.pptx and pull
 out the revenue table.&quot;</span>{`

`}<span className="cm"># the model calls inspect_document,</span>{`
`}<span className="cm"># then convert_document, and answers</span>
                </pre>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="who">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="agents" />
            What it is for
          </p>
          <div className="sheet-body">
            <div className="section-head">
              <h2>Four jobs, one unglamorous step.</h2>
            </div>

            <div className="jobs">
              <div>
                <div className="job-head">
                  <h3>
                    <Ico name="retrieval" />
                    Filling an index
                  </h3>
                  <span className="job-key">retrieval</span>
                </div>
                <p>
                  Chunks arrive with heading paths and page numbers, so a retrieved fragment can
                  still cite where it came from. Retrieval quality is capped by ingestion quality.
                </p>
              </div>
              <div>
                <div className="job-head">
                  <h3>
                    <Ico name="agents" />
                    Handing files to a model
                  </h3>
                  <span className="job-key">agents</span>
                </div>
                <p>
                  One MCP install and the agent reads decks, contracts and workbooks the same way it
                  reads source code.
                </p>
              </div>
              <div>
                <div className="job-head">
                  <h3>
                    <Ico name="evals" />
                    Building a test set
                  </h3>
                  <span className="job-key">evals</span>
                </div>
                <p>
                  Conversion is deterministic — the same bytes always produce the same Markdown — so
                  a fixture stays a fixture and a diff means something.
                </p>
              </div>
              <div>
                <div className="job-head">
                  <h3>
                    <Ico name="archives" />
                    Moving a decade of files
                  </h3>
                  <span className="job-key">archives</span>
                </div>
                <p>
                  Point it at a directory or a zip. It converts every member, reports what it could
                  not read, and never stops on the first bad file.
                </p>
              </div>
            </div>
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
                  <Ico name="noLlm" />
                  Does it use an LLM?
                </h3>
                <p>
                  No. There is no LLM call in the conversion path, which is what makes cost
                  predictable and output reproducible. An AI cleanup pass belongs after the
                  intermediate representation, never inside a parser.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="privacy" />
                  What happens to my documents?
                </h3>
                <p>
                  Uploads are never stored. The hosted demo converts in memory and discards; run the container and the file never leaves your network at
                  all. Even share links carry their excerpt inside the URL rather than a database.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="compare" />
                  How is this different from pdftotext or MarkItDown?
                </h3>
                <p>
                  Those give you the words. Papyrus keeps the structure the words were arranged in —
                  heading levels, table headers, reading order, page provenance — because that is the
                  part a model needs and the part flat text throws away.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="scan" />
                  What about scanned PDFs?
                </h3>
                <p>
                  It detects them and says so rather than returning a confident blank. Install the
                  OCR extra and pass <code>--ocr</code> to transcribe them; that path needs Tesseract
                  on the host and is approximate rather than deterministic.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="zip" />
                  Will it choke on a 400 MB zip of mixed junk?
                </h3>
                <p>
                  It will refuse it, on purpose, and tell you which ceiling it hit. Every limit —
                  size, pages, cells, archive members, compression ratio, nesting depth — is an
                  environment variable.
                </p>
              </div>
              <div>
                <h3>
                  <Ico name="addFormat" />
                  Can I add a format?
                </h3>
                <p>
                  A parser is one file of about 150 lines that returns the intermediate
                  representation. It inherits the whole invariant suite the moment its fixture lands,
                  so you find out immediately if it produces Markdown nobody can parse.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section id="local">
        <div className="shell band sheet">
          <p className="plate">
            <Ico name="local" />
            Where it runs
          </p>
          <div className="sheet-body close-grid">
            <div>
              <h2 className="close-title">Your documents never leave the building.</h2>
              <p className="lede">
                There is no LLM call in the conversion path. That makes cost predictable, output
                reproducible — the same bytes always produce the same Markdown — and deployment a
                matter of running a container next to the files it reads.
              </p>
              <div className="actions">
                <a className="btn" href="https://github.com/abhichat85/papyrus">
                  <GithubMark />
                  Get the source
                </a>
                <a className="btn btn--ghost" href="#top">
                  <Ico name="up" />
                  Try it above
                </a>
              </div>
            </div>

            <div>
              <table className="ledger">
                <thead>
                  <tr>
                    <th className="ledger-key">Guard</th>
                    <th>Default</th>
                  </tr>
                </thead>
                <tbody>
                  <tr><td>file size</td><td>50 MB</td></tr>
                  <tr><td>pdf pages</td><td>2,000</td></tr>
                  <tr><td>sheet cells</td><td>1,000,000</td></tr>
                  <tr><td>csv rows</td><td>50,000</td></tr>
                  <tr><td>archive members</td><td>500</td></tr>
                  <tr><td>compression ratio</td><td>200:1, then refused</td></tr>
                  <tr><td>archive nesting</td><td>3 deep</td></tr>
                  <tr><td>uploaded names</td><td>sanitised, no traversal</td></tr>
                </tbody>
              </table>
              <p className="ledger-note">
                Nothing uploaded is ever executed. Every limit is an environment variable.
              </p>
            </div>
          </div>
        </div>
      </section>

      <SiteFooter />
    </>
  );
}
