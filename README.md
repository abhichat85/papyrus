<!-- mcp-name: io.github.abhichat85/papyrus -->
<div align="center">

# Papyrus

**The universal document ingestion engine.**
Any file in — clean, structured, agent-ready Markdown out.

`pdf` `docx` `pptx` `xlsx` `csv` `json` `html` `epub` `eml` `ipynb` `rtf` `zip` `images` `code` `text`

</div>

---

Every AI agent, RAG index and eval harness starts with the same unglamorous
problem: the knowledge is locked in files, and models read text. Papyrus is
the layer that turns *anything* into Markdown a model can actually use —
deterministically, locally, and without an LLM call in the hot path.

```bash
papyrus convert report.pdf
```

```markdown
---
title: Annual Report 2025
source: {filename: report.pdf, format: pdf, sha256: 9f2a...}
converted_at: '2026-08-21T10:04:11+00:00'
document: {pages: 48, author: Finance}
word_count: 11482
---

# Annual Report 2025

<!-- papyrus:page 1 -->

## Executive Summary

Revenue grew 41% year over year...

| Metric | 2024 | 2025 |
| --- | ---: | ---: |
| Revenue | $10.0M | $14.1M |
```

## Why not just extract text?

Text extraction throws away the structure a model needs to reason.

| | Naive extraction | Papyrus |
|---|---|---|
| Headings | lost | recovered from the PDF outline, font ranking, or style names |
| Tables | flattened into prose | GFM tables with inferred headers and numeric alignment |
| Reading order | z-order / stream order | geometric reading order, tables excluded from the text pass |
| Running headers | repeated on every page | detected across pages and dropped |
| Provenance | none | sha256, source format, page anchors in the output |
| Retrieval | your problem | heading-aware `chunks.jsonl`, ready to embed |

## Install

```bash
pip install papyrus-engine            # CLI, Python library, MCP server
uvx --from papyrus-engine papyrus convert report.pdf   # or try it without installing
```

Optional extras: `[api]` for the HTTP service, `[ocr]` for scanned PDFs and
images (needs Tesseract on the host). From source: `git clone` this repo and
`uv pip install -e ".[api,dev]"`.

## Use it

**CLI**

```bash
papyrus convert deck.pptx -o out/            # markdown + assets
papyrus convert report.pdf --chunk           # + chunks.jsonl for RAG
papyrus convert docs/ -o out/ --recursive    # whole directory
papyrus inspect contract.docx                # what did it detect, and why
papyrus convert model.xlsx --stored-values    # 0.05 rather than the displayed 5%
papyrus formats                              # everything supported
```

**Python**

```python
from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True, images="extract"))

result.markdown          # str
result.document.blocks   # the IR — headings, tables, lists, code
result.chunks            # heading-aware chunks with page citations
result.write("out/")     # .md + .chunks.jsonl + assets/
```

**HTTP**

```bash
uvicorn papyrus.api.main:app --port 8787
curl -F file=@report.pdf http://localhost:8787/v1/convert
```

**MCP — give your agent eyes on any file**

```bash
claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp
```

Nothing to install first: `uvx` fetches it on the agent's first call. Any
MCP host works the same way: point it at `uvx --from papyrus-engine papyrus-mcp`.

Your agent can already read `.txt` and `.md`. This lets it read the PDF, the
deck and the spreadsheet too. Five tools: `inspect_document` (what is this,
and what would reading it cost?), `convert_document`, `convert_to_file`,
`convert_to_chunks`, `list_supported_formats`. Long documents paginate with
the exact next call in the footer, so a 300-page report never blows the
context window.

| Endpoint | Purpose |
|---|---|
| `POST /v1/convert` | one file → Markdown (JSON, raw Markdown, or a zip bundle); `include=chunks,compare,ir,manifest` adds them from the same parse; every response carries `X-Papyrus-Pages` |
| `POST /v1/chunk` | one file → chunks ready for an embedding job |
| `POST /v1/compare` | naive extraction and Papyrus, side by side |
| `POST /v1/detect` | identify a file without converting it |
| `POST /v1/inspect` | detect plus a page count (`pages`, `billable_pages_estimate`); null when not paged |
| `GET /v1/formats` | supported formats |
| `GET /health` | liveness (`/v1/health` too, and `/healthz` except on Cloud Run) |

**The demo site**

The landing page at `web/` is a live converter, not a mockup — drop a file
and it calls the same engine.

```bash
papyrus serve --port 8787        # terminal one
npm --prefix web run dev         # terminal two → http://localhost:3473
```

## Convert a link

Put the site's address in front of any public document link:

```
https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762
```

Add `?format=md` (or send `Accept: text/markdown`) to get the bare Markdown,
which is handy for scripts and agents. Use `curl -L`, since the double slash
is normalised with a redirect:

```bash
curl -L "https://papyrus-web.vercel.app/https://arxiv.org/pdf/1706.03762?format=md"
```

The server fetches only public http(s) addresses on ports 80 and 443,
re-checks every redirect, caps size and time, and caches each link's
result for 24 hours. Uploaded files are never stored.

## Show someone the difference

Every conversion in the demo has a **share** button. It builds a before/after
card — what a one-line text extraction returns from the same bytes, next to
what Papyrus returns — and a link preview image to go with it.

The excerpt travels *inside the link*, gzipped, rather than pointing at a
stored record. Nothing is persisted, links never expire, and there is no
database of other people's documents. `POST /v1/compare` returns the same
data if you want to build your own.

## Architecture

```
bytes ──▶ detect ──▶ parser ──▶ Document IR ──▶ renderer ──▶ markdown
             │          │            │              └─────▶ chunks.jsonl
          magic     one per      headings,          └─────▶ document.json
          bytes,    format       tables, lists,
          not the                code, images,
          filename               page anchors
```

The **Document IR** is the contract. Parsers never emit Markdown; renderers
never parse files. That is what makes a new format a self-contained ~150-line
file instead of a change to the whole pipeline — and it is why the same
engine can emit Markdown today and a different target tomorrow.

See [`AGENTS.md`](AGENTS.md) for the rules, and
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the detail.

## Safety

Papyrus is built to eat untrusted files. It never executes input, never
shells out, and holds everything in memory or a per-request temp dir that is
deleted on the way out. Enforced ceilings cover file size, PDF pages,
spreadsheet cells, CSV rows, archive members, compression ratio (zip bombs),
recursion depth and extracted assets. Uploaded filenames are sanitised
against path traversal before they touch disk.

## Live

| | |
|---|---|
| Demo | https://papyrus-web.vercel.app |
| Engine API | https://papyrus-engine-airhudpl3q-uc.a.run.app (Google Cloud Run; converting needs the site's key, `/docs` and `/v1/formats` are open) |

The hosted demo caps uploads at **4 MB** — that is the serverless request-body
limit, not Papyrus's — and converts the first **40 pages** of a PDF, so every
request answers inside its 60-second window. Run it locally and the ceilings
are 50 MB and 2,000 pages.

## Host the engine

`deploy/cloudrun.sh` deploys the engine to Google Cloud Run from this
Dockerfile: scale to zero, a hard cap on instances, and two optional
guards for a public demo — `PAPYRUS_API_KEY` (only callers with the key
can convert) and `PAPYRUS_RATE_LIMIT_PER_MINUTE` (per visitor). The script
explains each setting. The image listens on `$PORT` and runs
`$WEB_CONCURRENCY` worker processes.

## Run it locally, entirely

```bash
docker compose up
```

Engine on `:8787`, web on `:3473`. No document leaves the machine. There is
no LLM call in the conversion path, so cost is deterministic and output is
reproducible: the same bytes in produce the same Markdown out.

## Develop

```bash
make install    # venv + dependencies
make test       # 859 tests
make lint
make serve      # API on :8787
make web        # landing page on :3473
```

Binary test fixtures and demo documents are **built, not committed** — a
`.docx` in git is an opaque blob nobody can review. `make fixtures` and
`make samples` regenerate them from `tests/make_fixtures.py` and
`scripts/make_samples.py`.

## License

Papyrus's own code is **Apache-2.0**.

PDF support comes from [PyMuPDF](https://github.com/pymupdf/PyMuPDF), which
is dual-licensed under **AGPL-3.0** or a commercial license from Artifex.
Installing `papyrus-engine` installs PyMuPDF, so if you ship Papyrus inside
a product, or run it as a network service, PyMuPDF's AGPL terms apply to
that combined work unless you hold an Artifex license. Running it locally
or using it in open-source work is unaffected. Everything else Papyrus
depends on is under a permissive license.

---

Built by [Einstein Labs](https://einsteinlabs.ai).
