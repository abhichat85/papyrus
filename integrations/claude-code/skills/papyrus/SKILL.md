---
name: papyrus
description: Read documents that are not plain text by converting them to clean Markdown with Papyrus, a deterministic converter with no LLM in the loop. Use when asked to read, summarize, search or extract from PDFs, Word, PowerPoint or Excel files, HTML, EPUB, email, Jupyter notebooks, CSV/JSON, RTF, images or ZIP archives, or when preparing documents for retrieval (RAG) chunks.
---

# Papyrus

Papyrus turns PDFs, Office files, HTML, EPUB, email, notebooks and archives
into Markdown you can read. It is deterministic: no LLM runs during
conversion, so the same file always gives the same output, and files are
processed locally.

## Install

Add the MCP server once:

```sh
claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

PyPI is not live yet, so that line installs from source. Once `papyrus-engine`
is published, the line becomes `claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp`.

To read scanned pages and images (`ocr=true`), the machine also needs the
Tesseract program (`brew install tesseract` or `apt install tesseract-ocr`),
and the line takes the OCR extra:

```sh
claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus" papyrus-mcp
```

Once published, that line is `claude mcp add papyrus -- uvx --from "papyrus-engine[ocr]" papyrus-mcp`.

## Which tool to use

- `inspect_document`: start here when the file's type or size is unknown. It
  is cheap, returns no text, and reports the real format (from magic bytes),
  page or sheet counts, word count and estimated Markdown size.
- `convert_document`: read a file directly. Fine for small and medium files.
  Pass `max_chars` to bound the output.
- `convert_to_file`: for large documents and batches. It writes the Markdown
  to disk and reports what was written, so the text stays out of your
  context. Then read only the parts you need. It never replaces an existing
  file: the receipt lists what it left alone. Pass `overwrite=true` only
  when the user wants those files replaced (the same goes for
  `convert_to_chunks` with `save_to`).
- `convert_to_chunks`: when building a retrieval index. Returns
  heading-aware chunks with their source locations.
- `list_supported_formats`: check whether a format is handled before
  guessing.

## Workflow

1. Unknown or possibly large file: `inspect_document` first.
2. Small enough: `convert_document`. Large (many pages, big workbook, a ZIP
   of documents): `convert_to_file`, then read sections of the output.
3. Indexing for search: `convert_to_chunks`.
4. Read any warnings or notes a tool reports (`convert_document` and
   `inspect_document` surface them) before trusting the result.
5. A "Refused: ... outside PAPYRUS_MCP_ROOT" error means the server is
   confined to one directory. Work inside it; do not look for ways around it.

## Scanned PDFs and images

OCR is off by default. Without OCR, a PDF with no text layer converts to little or nothing (Papyrus warns
when at least half of the pages have no extractable text), and an image converts to a
placeholder plus a warning. Do not guess at the contents of a scanned page.

For scanned PDFs or images, ask for OCR: pass `ocr=true` to
`convert_document`, `convert_to_file` or `convert_to_chunks`. OCR runs locally
and needs `papyrus-engine[ocr]` and the Tesseract binary installed on the
machine; if either is missing you get one warning, not a failure. In that case
tell the user to install Tesseract and re-add the server with the OCR line from
the Install section. The CLI does the same with `--ocr`:

```sh
papyrus convert FILE -o out/ --ocr
```

## CLI fallback

If the MCP server is not available, use the command line:

```sh
papyrus convert FILE -o out/
```
