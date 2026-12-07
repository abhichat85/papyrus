# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Products

Papyrus is three products on one engine:

- **Papyrus Core:** the open-source engine. The `papyrus` CLI, Python
  library, MCP server, self-hosted HTTP server and Docker image.
  Apache-2.0, on PyPI as `papyrus-engine`.
- **Papyrus Cloud:** everything hosted for people. Today that's the web
  app: the free converter, the link trick
  (`<site>/<any document URL>`), before/after share cards and about 24
  free tools. Later it will add managed, private Papyrus deployments for
  teams.
- **Papyrus Dev:** the hosted developer API at `api.<domain>`, with keys,
  usage limits, plans and a `/dashboard`.

## Users

The site serves two audiences:

- **Everyday AI users** (students, office workers, founders) arrive for
  Papyrus Cloud. They hold a PDF, deck or spreadsheet that ChatGPT or
  Claude mangled, and want clean Markdown now, with no sign-up.
- **Developers** (AI engineers wiring documents into agents, retrieval
  indexes and eval sets) arrive from GitHub, Show HN, PyPI, MCP
  directories or a search for "PDF to Markdown". They judge a tool by
  running it. They adopt Papyrus Core, and use Papyrus Dev when they'd
  rather not run it themselves.

Lead with the simple promise for everyone. Let developers find the
infrastructure underneath.

## Product Purpose

Papyrus turns files into clean, structured Markdown a model can use:
PDF, Word, PowerPoint, Excel, HTML, EPUB, email, notebooks, CSV/JSON, RTF
and ZIP archives. It exists because every agent, index and eval starts
with knowledge locked in files that models read badly.

Success, for each audience:
- **Everyday users** convert their own file and come back.
- **Developers** install Core (`pip install papyrus-engine` or
  `claude mcp add`), or create a Dev key.

## Positioning

**"Any file. Agent-ready Markdown."** The structure survives, not just
the words: headings, tables with their headers, reading order and page
provenance.

**No LLM in the conversion path,** so the same file always gives the same
Markdown, and Core runs entirely on the user's machine. PDF tables use a
small local layout model, so never claim "no AI" or "no model".

Papyrus leads on:
- breadth across Office formats
- speed with no GPU
- repeatable output
- the MCP experience

ML and vision-model tools (Docling, Marker, MinerU) lead on scanned and
hard PDFs. Say so plainly.

## Operating Context

Visitors compare Papyrus with MarkItDown, Docling, Marker and plain text
extraction.

Papyrus Cloud's limits:
- 4 MB per upload, which is the hosting platform's request limit
- the first 40 pages of a PDF
- a 40-second time budget

Run locally, Core allows 50 MB and 2,000 pages.

Papyrus Dev is in invite-only beta until the domain and the terms and
privacy pages exist. Its beta Free plan, from the approved 1.0 spec
(§6.4):
- 1,000 pages a month
- 10 MB per file
- 50 pages per document
- 10 requests a minute

Paid plans come after the beta and after the PyMuPDF license review.

## Capabilities and Constraints

- **Uploads are never stored.** The link trick caches each public URL's
  conversion for 24 hours. Share links carry their excerpt inside the
  URL.
- **Formats:** the support matrix (`src/papyrus/formats.json`) is the
  only source for format claims. Scanned PDFs and images need Core's
  optional OCR extra and aren't converted by Cloud or Dev in 1.0.
- **License:** Papyrus's code is Apache-2.0. Its PDF dependency, PyMuPDF,
  is AGPL-3.0, which the README discloses. Paid Dev plans wait on the
  license review.

## Brand Commitments

- Name: Papyrus, by Einstein Labs. The three products are always written
  as "Papyrus Core", "Papyrus Cloud" and "Papyrus Dev" on first use.
- The live converter stays the first thing a visitor can use on the
  homepage.
- **Copy may change; claims may not outrun evidence.** Every claim links
  to a test, a benchmark row, the support matrix, or a doc.

## Evidence on Hand

- The live converter and the sample documents (`web/public/samples`).
- The before/after comparison (`POST /v1/compare`).
- `bench/RESULTS.md`: Papyrus against MarkItDown, Docling, Marker and
  MinerU on 37 files. Papyrus has the fastest median time per document;
  MarkItDown is faster on PDFs but drops PDF headings, and Docling is about
  7× slower per document on the same machine. Papyrus leads MarkItDown on heading recall (94% against
  62%) and trails it and Docling on table-cell recall.
- **Absent, so never invent them:** user counts, customer logos,
  testimonials and GitHub star counts.

## Product Principles

1. Show the file converting; never ask the visitor to take structure on
   trust.
2. Make plain, specific claims a builder can check in a minute.
3. Nothing leaves the visitor's machine with Core. With Cloud and Dev,
   say exactly what happens to the file.
4. Fast and light: every page works on a phone.

## Accessibility & Inclusion

WCAG 2.1 AA across the public site, docs and dashboard. Honour
reduced-motion preferences for any animation.
