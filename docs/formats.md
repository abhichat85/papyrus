# Formats

What Papyrus reads, and how. This table is generated from the format matrix in
`src/papyrus/formats.json` by `scripts/render_formats_table.py`, so it cannot
drift from the code; CI fails if it is stale.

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

Papyrus detects a file by its magic bytes, not its extension, so a renamed
file is read as what it is. Run `papyrus formats` to list the formats your
install handles.

## Scanned pages and images

Papyrus is for digital documents. Scanned pages and images convert fully only
when you run Papyrus Core locally with OCR: install `papyrus-engine[ocr]`,
install the Tesseract program, and pass `--ocr` on the command line (or the
`ocr` form field to the [HTTP API](http-api.md)). Without OCR, a PDF warns when
at least half its pages have no text, and an image gives a placeholder plus a
warning. The [MCP tools](mcp.md) take `ocr=true` (same requirements).

## Legacy Office files

`.doc`, `.xls` and `.ppt` are recognised and refused, with an error that says
to save the file as `.docx`, `.xlsx` or `.pptx` first. Audio and video are not
in 1.0: they are recognised by their content or extension and refused with an
unsupported-format error (CLI exit code 1, HTTP `415 unsupported_format`), as
is any binary file Papyrus does not recognise. See
[Troubleshooting](troubleshooting.md#an-audio-or-video-file-is-refused).

## Read next

- [Troubleshooting](troubleshooting.md) — scanned pages, legacy Office files and other refusals.
- [Installation](installation.md) — add OCR for scanned pages and images.
- [Architecture](ARCHITECTURE.md) — how a file goes from bytes to Markdown.
