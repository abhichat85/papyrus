<!-- mcp-name: io.github.abhichat85/papyrus -->
<div align="center">

# Papyrus

**The universal document ingestion engine.**
Any file in — clean, structured, agent-ready Markdown out.

`pdf` `docx` `pptx` `xlsx` `csv` `json` `html` `epub` `eml` `ipynb` `rtf` `zip` `images` `code` `text`

</div>

---

## What Papyrus is

Every AI agent, RAG index and eval harness starts with the same unglamorous
problem: the knowledge is locked in files, and models read text. Papyrus is
the layer that turns *anything* into Markdown a model can actually use —
deterministically, locally, and with no LLM in the conversion path.

It comes in three parts:

- **Papyrus Core** is this repository: the open-source (Apache-2.0) engine, a
  CLI, a Python library, an HTTP API and an MCP server.
- **Papyrus Cloud** is the hosted web app, a live converter built on the same
  engine, at <https://papyrus-web.vercel.app>.
- **Papyrus Dev** is the engine as a hosted API, in private beta, request access:
  ask at <https://papyrus-web.vercel.app/dev> (see [docs/dev.md](https://github.com/abhichat85/papyrus/blob/main/docs/dev.md)). Until you are in, run
  the HTTP API yourself (see [REST API](#rest-api)).

## Why Papyrus

Text extraction throws away the structure a model needs to reason.

| | Naive extraction | Papyrus |
|---|---|---|
| Headings | lost | recovered from the PDF outline, font ranking, or style names |
| Tables | flattened into prose | GFM tables with inferred headers and numeric alignment |
| Reading order | z-order / stream order | geometric reading order, tables excluded from the text pass |
| Running headers | repeated on every page | detected across pages and dropped |
| Provenance | none | sha256, source format, page anchors in the output |
| Retrieval | your problem | heading-aware `chunks.jsonl`, ready to embed |

There is no LLM call in the conversion path, so cost is deterministic and
output is reproducible: the same bytes in produce the same Markdown out.

## Quick demo

The same page of a PDF, first with one-line text extraction, then with
Papyrus. Both are real output for `tests/fixtures/sample.pdf`.

Naive extraction:

```text
Papyrus Test Report | Confidential
Annual Report
Executive Summary
Revenue grew forty one percent year over year, ahead of the
conservative plan set at the start of the period.
- Enterprise pipeline doubled
- Churn fell to 1.2 percent
- Two new regions opened
1
```

Papyrus (frontmatter trimmed):

```markdown
---
title: Papyrus Test Report
source: {filename: sample.pdf, format: pdf, sha256: e50f7176...}
document: {pages: 3, author: Einstein Labs}
---

<!-- papyrus:page 1 -->

# Annual Report

## Executive Summary

Revenue grew forty one percent year over year, ahead of the conservative plan set at the start of the period.

- Enterprise pipeline doubled
- Churn fell to 1.2 percent
- Two new regions opened
```

The running header and the page number are gone, the headings are headings,
and the list is a list. Every conversion in the Papyrus Cloud demo also has a
**share** button that builds this before/after card from your own file. The
excerpt travels *inside the link*, gzipped, so nothing is persisted and there
is no database of other people's documents. `POST /v1/compare` returns the
same data if you want to build your own.

## Supported formats

Generated from `papyrus.formats.support_matrix()`, which the tests check
against the parser registry and the fixtures. Regenerate with
`python scripts/render_formats_table.py`.

<!-- formats:start -->
| Format | Extensions | Status | Notes |
| --- | --- | --- | --- |
| PDF (digital) | `.pdf` | Supported | Headings, tables, columns, page anchors. Running headers and footers are removed. |
| PDF (scanned) | `.pdf` | Local only, with OCR | Hosted conversion shows a clear "run locally with OCR" warning. |
| Word (DOCX) | `.docx`, `.docm` | Supported | Headings, lists, tables (merged cells), images where they appear, charts as tables, and tracked changes (as accepted). |
| PowerPoint (PPTX) | `.pptx`, `.pptm` | Supported | Slides in reading order, tables and speaker notes. |
| Spreadsheets (XLSX, CSV, TSV) | `.xlsx`, `.xlsm`, `.csv`, `.tsv`, `.tab` | Supported | Displayed or stored values, merged cells, comments. Hidden sheets are skipped unless asked for. |
| HTML and web pages | `.html`, `.htm`, `.xhtml` | Supported | Through upload or the link trick. Navigation, page headers and footers, scripts and forms are dropped. |
| Text, Markdown and code | `.txt`, `.text`, `.log`, `.rst`, `.srt`, `.vtt`, and more | Supported | Markdown passes through (frontmatter kept); code becomes a fenced block with its language. Plain text keeps its line breaks, a log becomes a code block, and subtitles one paragraph per cue with its timing. |
| Data (JSON, JSONL, XML) | `.json`, `.jsonl`, `.ndjson`, `.xml`, `.rss`, `.atom` | Supported | Records become tables where they are uniform, and headings and key/value lists where they are not. |
| EPUB | `.epub` | Supported | Chapters in spine (reading) order, with headings, tables and images. |
| Email (EML) | `.eml` | Supported | Headers as key/values and the body; attachment names go in metadata. |
| Jupyter notebooks (IPYNB) | `.ipynb` | Supported | Markdown cells, code cells with their language, and text outputs. |
| Rich Text (RTF) | `.rtf` | Supported | Text, paragraphs, bold and italic. |
| ZIP archives | `.zip` | Supported | Converted file by file; each member keeps its own heading. |
| Images | `.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.tif`, and more | Local only, with OCR | Hosted returns the image's facts without OCR, with a "run locally with OCR" warning. |
| Legacy Office (.doc, .xls, .ppt) | `.doc`, `.xls`, `.ppt` | Detected, not converted | Recognised and refused; the error says to save it as .docx, .xlsx or .pptx first. |
| Audio and video | `.mp3`, `.wav`, `.m4a`, `.mp4`, `.mov`, `.webm`, and more | Not in 1.0 | Not in 1.0. Recognised by content or extension and refused with an unsupported-format error. |
<!-- formats:end -->

Scanned PDFs and images convert fully only when you run Papyrus locally with
OCR (the `[ocr]` extra and Tesseract on the host). Legacy `.doc`, `.xls` and
`.ppt` files are detected and refused with a message that says to save them
as `.docx`, `.xlsx` or `.pptx` first. Audio and video are not in 1.0.

## Installation

PyPI is not live yet, so install from source. This gets the CLI, the Python
library and the MCP server:

```sh
pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
```

Once `papyrus-engine` is published, `pip install papyrus-engine` will do the
same, and `uvx --from papyrus-engine papyrus convert report.pdf` will try it
without installing.

Optional extras: `[api]` for the HTTP service, `[ocr]` for scanned PDFs
and images (needs Tesseract on the host), and `[langchain]` and `[llamaindex]`
for the framework integrations below. To work on Papyrus itself, clone
the repo and run `uv pip install -e ".[api,dev]"`; see
[`CONTRIBUTING.md`](https://github.com/abhichat85/papyrus/blob/main/CONTRIBUTING.md).

Check the install:

```bash
papyrus --version
```

## CLI quickstart

```bash
papyrus convert report.pdf                       # Markdown on stdout
papyrus convert deck.pptx -o out/                # Markdown + assets
papyrus convert report.pdf --chunk -o out/       # + chunks.jsonl for RAG
papyrus convert docs/ -o out/ --recursive        # a whole directory
papyrus inspect contract.docx                    # what did it detect, and why
papyrus convert model.xlsx --stored-values       # 0.05 rather than the displayed 5%
papyrus formats                                  # everything supported
```

Run `papyrus convert --help` for every flag. More runnable examples are in
[`examples/`](https://github.com/abhichat85/papyrus/blob/main/examples/README.md); CI runs each of them.

## Python quickstart

```python
from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True, images="extract"))

result.markdown          # str
result.document.blocks   # the IR — headings, tables, lists, code
result.chunks            # heading-aware chunks with page citations
result.write("out/")     # .md + .chunks.jsonl + assets/
```

## REST API

Start the server (it needs the `[api]` extra), then call it:

```sh
papyrus serve --port 8787
```

```bash
curl -F file=@report.pdf http://localhost:8787/v1/convert
curl -F file=@report.pdf http://localhost:8787/v1/chunk
curl -F file=@report.pdf http://localhost:8787/v1/inspect
curl http://localhost:8787/v1/formats
curl http://localhost:8787/health
```

| Endpoint | Purpose |
|---|---|
| `POST /v1/convert` | one file → Markdown (JSON, raw Markdown, or a zip bundle); `include=chunks,compare,ir,manifest` adds them from the same parse; every response carries `X-Papyrus-Pages` |
| `POST /v1/chunk` | one file → chunks ready for an embedding job |
| `POST /v1/compare` | naive extraction and Papyrus, side by side |
| `POST /v1/detect` | identify a file without converting it |
| `POST /v1/inspect` | detect plus a page count (`pages`, `billable_pages_estimate`); null when not paged |
| `GET /v1/formats` | supported formats |
| `GET /health` | liveness (`/v1/health` too, and `/healthz` except on Cloud Run) |

Errors share one shape, with request IDs; the codes are listed in
[`docs/errors.md`](https://github.com/abhichat85/papyrus/blob/main/docs/errors.md). A Node example is in
[`examples/http_api.ts`](https://github.com/abhichat85/papyrus/blob/main/examples/http_api.ts).

**Convert a link.** Put the Papyrus Cloud address in front of any public
document link:

```text
https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762
```

Add `?format=md` (or send `Accept: text/markdown`) to get the bare Markdown,
which is handy for scripts and agents. Use `curl -L`, since the double slash
is normalised with a redirect:

```sh
curl -L "https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762?format=md"
```

The server fetches only public http(s) addresses on ports 80 and 443,
re-checks every redirect, caps size and time, and caches each link's result
for 24 hours. Uploaded files are never stored.

**Hosted limits.** The Papyrus Cloud demo caps uploads at **4 MB** (that is
the serverless request-body limit, not Papyrus's) and converts the first
**40 pages** of a PDF, so every request answers inside its 60-second window.
Run it locally and the ceilings are 50 MB and 2,000 pages. The engine behind
the site, the Cloud Run engine, needs the site's key to convert; its `/docs`
and `/v1/formats` are open.

## MCP setup

Give your agent eyes on any file. Your agent can already read `.txt` and
`.md`; this lets it read the PDF, the deck and the spreadsheet too.

```sh
claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

Or in one click, in Cursor or VS Code:

[![Install in Cursor](https://cursor.com/deeplink/mcp-install-dark.svg)](https://cursor.com/install-mcp?name=papyrus&config=eyJjb21tYW5kIjoidXZ4IiwiYXJncyI6WyItLWZyb20iLCJnaXQraHR0cHM6Ly9naXRodWIuY29tL2FiaGljaGF0ODUvcGFweXJ1cyIsInBhcHlydXMtbWNwIl19)
[![Install in VS Code](https://img.shields.io/badge/VS_Code-Install_Papyrus-0098FF?style=flat-square&logo=visualstudiocode&logoColor=white)](https://vscode.dev/redirect?url=vscode%3Amcp%2Finstall%3F%257B%2522name%2522%253A%2522papyrus%2522%252C%2522command%2522%253A%2522uvx%2522%252C%2522args%2522%253A%255B%2522--from%2522%252C%2522git%252Bhttps%253A%252F%252Fgithub.com%252Fabhichat85%252Fpapyrus%2522%252C%2522papyrus-mcp%2522%255D%257D)

Nothing to install first: `uvx` fetches it on the agent's first call. Once
`papyrus-engine` is on PyPI the line becomes
`claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp`. Any MCP
host works the same way: point it at the `uvx` command.

To read scanned pages and images through MCP (`ocr=true`), install Tesseract
on the machine and add the OCR extra to the line:

```sh
claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus" papyrus-mcp
```

Five tools: `inspect_document` (what is this, and what would reading it
cost?), `convert_document`, `convert_to_file`, `convert_to_chunks`,
`list_supported_formats`. Long documents paginate with the exact next call in
the footer, so a long report never blows the context window. See
[`examples/mcp_claude_code.md`](https://github.com/abhichat85/papyrus/blob/main/examples/mcp_claude_code.md).

### Integrations and docs

- **LangChain and LlamaIndex.** `papyrus.integrations.langchain.PapyrusLoader` and
  `papyrus.integrations.llamaindex.PapyrusReader` turn each heading-aware chunk into one
  document, with its heading path, page and checksum as metadata. See
  [`docs/integrations.md`](https://github.com/abhichat85/papyrus/blob/main/docs/integrations.md).
- **Claude Code skill.** [`integrations/claude-code/`](https://github.com/abhichat85/papyrus/blob/main/integrations/claude-code/README.md)
  teaches Claude when to reach for the MCP tools.
- **Developer docs.** Start with [`docs/quickstart.md`](https://github.com/abhichat85/papyrus/blob/main/docs/quickstart.md); the CLI, Python,
  HTTP API, MCP, Docker and output-package references and the guides are in
  [`docs/`](https://github.com/abhichat85/papyrus/tree/main/docs).

## Docker and self-hosting

To run everything locally, with the engine on `:8787` and the web app on
`:3473`:

```sh
docker compose up
```

No document leaves the machine. To host the engine yourself,
`deploy/cloudrun.sh` deploys it to Google Cloud Run from this repo's
Dockerfile: scale to zero, a hard cap on instances, and two optional guards
for a public demo — `PAPYRUS_API_KEY` (only callers with the key can convert)
and `PAPYRUS_RATE_LIMIT_PER_MINUTE` (per visitor). The script explains each
setting. The image listens on `$PORT` and runs `$WEB_CONCURRENCY` worker
processes.

The web app in `web/` is a live converter, not a mockup: drop a file and it
calls the same engine. To run it against a local engine:

```sh
papyrus serve --port 8787        # terminal one
npm --prefix web run dev         # terminal two → http://localhost:3473
```

## Output structure

`papyrus convert report.pdf -o out/` writes a package:

```text
out/
  report.md             # Markdown with a YAML provenance header and page anchors
  report.chunks.jsonl   # with --chunk: heading-aware chunks with page citations
  report.json           # with --ir: the Document IR
  assets/               # extracted images, when the file has any
```

Every file records where it came from: the frontmatter carries the source
filename, format and sha256, and `<!-- papyrus:page N -->` anchors mark page
boundaries. The Document IR is versioned (`schema_version`), with a JSON
Schema in [`docs/ir.schema.json`](https://github.com/abhichat85/papyrus/blob/main/docs/ir.schema.json) and a reference in
[`docs/IR.md`](https://github.com/abhichat85/papyrus/blob/main/docs/IR.md).

## Architecture

```text
bytes → detect → parser → Document IR → renderer → Markdown
                              │
                              ├──→ chunks.jsonl
                              └──→ document.json
```

Detection reads magic bytes, not the filename. There is one parser per
format, and a parser never emits Markdown. The **Document IR** (headings,
tables, lists, code, images, page anchors) is the contract: renderers never
parse files. That is what makes a new format a self-contained ~150-line file
instead of a change to the whole pipeline, and it is why the same engine can
emit Markdown today and a different target tomorrow.

See [`AGENTS.md`](https://github.com/abhichat85/papyrus/blob/main/AGENTS.md) for the rules and
[`docs/ARCHITECTURE.md`](https://github.com/abhichat85/papyrus/blob/main/docs/ARCHITECTURE.md) for the detail.

## Benchmarks

37 real public documents, scored against ground truth taken from the source
files themselves, never from any tool's output. Run 2026-12-07 on GitHub
Actions (`ubuntu-latest`, CPU only), every tool in its own job on a machine
GitHub assigned. The CPUs differed, so each tool's job also converted the corpus
with Papyrus on the same machine: the "same machine" row compares speed on one
CPU, and the absolute times come from each job's own machine.

| | Papyrus 0.1.0 | MarkItDown 0.1.9 | Docling 2.156.0 | Marker 2.2.1 fast | Marker 2.2.1 balanced | MinerU 4.3.0 basic |
|---|---:|---:|---:|---:|---:|---:|
| converted (of 37 real documents) | 37 | 36 | 33 | 28 of 35 accepted | 20 of 35 accepted | 8 of 8 accepted |
| text recall | **95%** | 91% | 94% | 92% | 97% | 94% |
| heading recall | 94% | 62% | 91% | 80% | 67% | **99%** |
| table cell recall | 87% | **94%** | 95% | 66% | 65% | — |
| median seconds per document | **0.02** | 0.13 | 0.16 | 1.96 | 3.22 | 22.19 |
| median time vs Papyrus, same machine (Papyrus = 1×) | 1× | 4.3× | 7.1× | 73× | 258× | 7.9× |
| seconds for all 7 PDFs | 55.8 | **30.3** | — (6 of 7 converted) | 107 | — (1 of 7 converted) | 273 |
| seconds per PDF page | 0.30 | **0.16** | 3.30 (6 of 7 PDFs) | 0.57 | 51.26 (1 of 7 PDFs) | 1.44 |
| failures / timeouts | 0 / 0 | 1 / 0 | 3 / 1 | 7 / 0 | 4 / 11 | 0 / 0 |

Papyrus has the fastest median time per document of every tool in the
benchmark, and the best text recall of the tools that converted every
document (Marker balanced scores 97% on the 20 of 35 documents it converted
within the time limit). MarkItDown is faster on PDFs
(seconds for all 7 PDFs) but drops PDF structure: it finds 0% of PDF
headings. Docling has the best table-cell recall and is about 7× slower than
Papyrus per document on the same machine. Marker and MinerU are PDF-first and do best on the scanned
PDF, where OCR is on by default; Papyrus's OCR is opt-in, so out of the box
it reads nothing from a scan. Papyrus's gaps are Excel, HTML tables and scans
without opt-in OCR, which [`bench/ANALYSIS.md`](https://github.com/abhichat85/papyrus/blob/main/bench/ANALYSIS.md) explains,
along with the four bugs the benchmark found and the fixes that followed.
Full results, method and versions: [`bench/RESULTS.md`](https://github.com/abhichat85/papyrus/blob/main/bench/RESULTS.md).

## Privacy and security

Papyrus is built to eat untrusted files. It never executes input. The
only external program is Tesseract, when the optional OCR extra is installed
and enabled. Papyrus reads uploads into memory and never writes them to disk
itself (the web framework can buffer a large upload in temporary scratch space
while it arrives), and they are never stored. Enforced ceilings cover
file size, PDF pages, spreadsheet cells, CSV rows, archive members,
compression ratio (zip bombs), recursion depth and extracted assets. Uploaded
filenames are sanitised against path traversal before they touch disk. There
is no LLM call in the conversion path, and run locally, no document leaves
the machine.

To report a vulnerability, follow [`SECURITY.md`](https://github.com/abhichat85/papyrus/blob/main/SECURITY.md).

## Roadmap

Papyrus is at 0.1.0, heading for 1.0. Next up: publishing `papyrus-engine` to
PyPI, and Papyrus Dev, a hosted API. Changes are recorded in
[`CHANGELOG.md`](https://github.com/abhichat85/papyrus/blob/main/CHANGELOG.md).

## Contributing

Contributions are welcome, especially new parsers. The one rule: **parsers
never emit Markdown**; everything meets at the Document IR. Setup, tests,
how to add a parser, and how to ship one as its own package are in
[`CONTRIBUTING.md`](https://github.com/abhichat85/papyrus/blob/main/CONTRIBUTING.md). Binary test fixtures and demo
documents are built, not committed: `make fixtures` and `make samples`
regenerate them. Please follow the [Code of Conduct](https://github.com/abhichat85/papyrus/blob/main/CODE_OF_CONDUCT.md).

**Sponsors.** Papyrus has a small, clearly labelled sponsor slot on the website
(never in converted output, the CLI, MCP or the API). Details are at
[papyrus-web.vercel.app/sponsor](https://papyrus-web.vercel.app/sponsor).

## License

Papyrus's own code is **Apache-2.0**.

PDF support comes from [PyMuPDF](https://github.com/pymupdf/PyMuPDF), which
is dual-licensed under **AGPL-3.0** or a commercial license from Artifex.
Installing `papyrus-engine` installs PyMuPDF, so if you ship Papyrus inside
a product, or run it as a network service, PyMuPDF's AGPL terms apply to
that combined work unless you hold an Artifex license. Running it locally
or using it in open-source work is unaffected. Of the rest, the `hosted` extra adds
`psycopg` (LGPL-3.0), `certifi` (MPL-2.0, pulled in by the HTTP stack) is
weak-copyleft, and older `chardet` releases the version range allows are
LGPL-2.1 (current ones are 0BSD). Everything else is MIT, BSD or Apache-2.0.
See [NOTICE](https://github.com/abhichat85/papyrus/blob/main/NOTICE).

---

Built by [Einstein Labs](https://einsteinlabs.ai).
