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
claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp
```

## Which tool to use

- `inspect_document`: start here when the file's type or size is unknown. It
  is cheap, returns no text, and reports the real format (from magic bytes),
  page or sheet counts, word count and estimated Markdown size.
- `convert_document`: read a file directly. Fine for small and medium files.
  Pass `max_chars` to bound the output.
- `convert_to_file`: for large documents and batches. It writes the Markdown
  to disk and reports what was written, so the text stays out of your
  context. Then read only the parts you need.
- `convert_to_chunks`: when building a retrieval index. Returns
  heading-aware chunks with their source locations.
- `list_supported_formats`: check whether a format is handled before
  guessing.

## Workflow

1. Unknown or possibly large file: `inspect_document` first.
2. Small enough: `convert_document`. Large (many pages, big workbook, a ZIP
   of documents): `convert_to_file`, then read sections of the output.
3. Indexing for search: `convert_to_chunks`.
4. Check any warnings the tools report before trusting the result.

## Scanned PDFs and images

Pages with no text layer, and image files, need OCR. OCR runs locally and is
optional: install with `papyrus-engine[ocr]`. Without it Papyrus warns that
the pages were not read rather than inventing text. Do not guess at the
contents of a scanned page.

## CLI fallback

If the MCP server is not available, use the command line:

```sh
papyrus convert FILE -o out/
```
