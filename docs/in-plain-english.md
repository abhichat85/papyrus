# In plain English

What Papyrus is, what problem it solves and who it is for, with no code.

If you are evaluating Papyrus, explaining it to a colleague, or just want to
know what it does before you install anything, start here.

## The problem

AI tools read text. The knowledge a business runs on mostly does not live in
text: it lives in PDFs, Word files, slide decks and spreadsheets.

When an AI tool opens one of those files the quick way, it gets a flat stream
of characters. The structure that made the document readable is gone:

- **Headings lose their rank.** "Executive Summary" looks like any other line.
- **Tables fall apart.** A neat grid of figures becomes a run of numbers with
  no columns, so the model cannot tell which figure belongs to which row.
- **Page furniture repeats.** The running header and the page number appear
  in the middle of every page's text.
- **Columns interleave.** A two-column page is read straight across, mixing
  the two.

The model then reasons over the mess, and its answers are only as good as
what it was given.

## What Papyrus does

Papyrus reads the file, recovers its structure and writes it out as clean
Markdown: the plain-text format AI tools read well, where a heading is
marked as a heading, a list as a list and a table as a table.

Here is the same page of a PDF read the quick way, then by Papyrus:

```text
Papyrus Test Report | Confidential
Annual Report
Executive Summary
Revenue grew forty one percent year over year, ahead of the
conservative plan set at the start of the period.
- Enterprise pipeline doubled
1
```

```text
# Annual Report

## Executive Summary

Revenue grew forty one percent year over year, ahead of the conservative plan set at the start of the period.

- Enterprise pipeline doubled
```

The running header and the page number are gone, and the headings are
headings. Papyrus also records where everything came from (the file, its
checksum and the page each passage is on), and it can cut a document into
sections for a search index, each one labelled with its heading and page, so
an answer can say where it found its facts.

## What "deterministic, no LLM" means

Papyrus does not send your document to an AI model to rewrite it. It reads the
structure the file already has, such as Word's heading styles, a PDF's
outline and font sizes, or a spreadsheet's cells, and applies fixed rules.
PDF tables are found by a small layout model that runs on your machine; it is
not a language model. In practice that means:

- **The same file always gives the same output.** Run it today or next year
  and you get the same Markdown, so a change in the output means the document
  changed.
- **Nothing is invented.** Papyrus can leave something out, and says so in a
  warning, but it does not make up text that is not in the file.
- **There is no per-page AI bill.** Converting costs only the computer it
  runs on.
- **It can run with no network.** Papyrus Core works on a laptop that is
  offline, so a confidential file never has to leave it.

The trade-off is that Papyrus does not interpret, summarise or answer
questions. It prepares documents for the tool that does.

## The three products

- **Papyrus Core** is the open-source engine (Apache-2.0). It runs on your own
  machine as a command-line tool, a Python library, a local web service, or an
  add-on that lets AI coding agents such as Claude Code and Cursor read files.
  Your files stay on your machine.
- **Papyrus Cloud** is the website: drop a file in the browser and copy the
  Markdown, with nothing to install. It runs the same engine, so the output is
  the same. Papyrus Cloud takes files up to 4 MB and reads the first 40 pages
  of a PDF.
- **Papyrus Dev** is the engine as a hosted service for developers, who send
  files from their own code. It is in private beta: request access.

## Who it is for

- **Teams building AI assistants or search over their own documents**, who
  need the text to keep its headings, tables and page numbers.
- **Developers using AI coding agents**, who want the agent to read a PDF, a
  deck or a spreadsheet, not just plain text files.
- **Anyone who needs a clean Markdown copy of a document**, for a wiki, a
  repository or a review.
- **People whose documents must not leave their machine**, who can run
  Papyrus Core entirely offline.

## What it does not do

- **Scanned pages need OCR.** A scanned PDF or a photo of a page has no text
  inside it to read. Papyrus Core can read it with optional OCR (text
  recognition) on your own machine; the hosted products do not run OCR.
- **Old Office files are refused.** `.doc`, `.xls` and `.ppt` files are
  recognised, and Papyrus asks you to save them as `.docx`, `.xlsx` or
  `.pptx` first.
- **No audio or video.** Papyrus reads documents, not recordings.

The full list is on the [Formats](formats.md) page.

## Read next

- [Quickstart](quickstart.md) — convert your first document in a few minutes.
- [Choose your interface](interfaces.md) — command line, Python, agents, a server or the hosted products.
- [Security](security.md) — how Papyrus treats every file as hostile, and the limits it enforces.
