# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Builders first: AI engineers wiring documents into agents, retrieval
indexes and eval sets. They arrive from Show HN, r/LocalLLaMA, PyPI or an
MCP directory, usually holding a file their current tool mangled, and they
judge a tool by running it, not by reading claims. A consumer audience
(students and office workers pasting files into ChatGPT) is planned for a
separate free-tools site; it is not this page's audience.

## Product Purpose

Papyrus turns any file into clean, structured Markdown a model can use:
PDF, Word, PowerPoint, Excel, HTML, EPUB, email, notebooks, CSV/JSON, RTF,
images and ZIP archives. It exists because every agent, index and eval
starts with knowledge locked in files that models cannot read. Success on
this page: a visitor drops their own file into the live converter, sees
structure survive, then installs it (CLI, Python, HTTP or MCP).

## Positioning

Deterministic structure, not just words: headings, tables with their
headers, reading order and page provenance survive, with no LLM in the
conversion path, so the same bytes always produce the same Markdown and it
runs entirely on the user's machine. Every format meets at one Document IR;
parsers never emit Markdown.

## Operating Context

Visitors evaluate it next to MarkItDown, Docling, Marker and plain text
extraction. They try the hosted demo (4 MB upload cap; 50 MB locally),
then install via `pip install papyrus-engine`, `uvx`, Docker, or
`claude mcp add`. The MCP server exposes five tools shaped around the
context window.

## Capabilities and Constraints

- Live converter on the page calls the real engine; share links carry the
  excerpt inside the URL, nothing is stored.
- Formats: 15 families (the page currently says "22 formats", which counts
  internal fallbacks; correcting it is planned in the launch plan).
- Scanned PDFs need the optional OCR extra; output is then approximate.
- Hosted engine moves to a container host before launch (it no longer fits
  Vercel's function limit).
- License: Papyrus code is Apache-2.0; its PDF dependency PyMuPDF is
  AGPL-3.0, disclosed in the README.

## Brand Commitments

- Name: Papyrus, by Einstein Labs.
- The existing page copy, claims and section content stay as they are; a
  visual redesign restyles them, it does not rewrite them.
- The live converter stays the first thing a visitor can use.

## Evidence on Hand

- The live converter and sample documents (`web/public/samples`, built by
  `scripts/make_samples.py`).
- The before/after comparison (`POST /v1/compare`).
- Public stress-test corpus: `bench/corpus.json` (38 documents).
- Absent, must not be invented: user counts, customer logos, testimonials,
  benchmark scores against other tools (the benchmark is not run yet),
  GitHub star counts.

## Product Principles

1. Show the file converting; never ask the visitor to take structure on
   trust.
2. Plain, specific claims a builder can verify in a minute.
3. Nothing leaves the machine unless the visitor chooses the hosted demo.
4. Fast and light: the page is a tool demo first, and must work on a phone.

## Accessibility & Inclusion

No product-specific requirement established beyond WCAG 2.1 AA for the
public site, and honouring reduced-motion preferences for any animation.
