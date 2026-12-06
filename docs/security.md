# Security

Papyrus treats every input file as hostile. This page says what it does
about that and how to report a problem.

## What Papyrus Core does

- **Never executes input.** Conversion reads bytes and builds the
  [Document IR](IR.md). The only external program is Tesseract, when you have
  installed the OCR extra and turned OCR on, and it is called with file paths
  Papyrus controls.
- **No LLM in the loop.** The same bytes give the same Markdown. PDF tables
  use a small local layout model.
- **Detects by magic bytes, not by file name**, so a renamed file is read as
  what it is.
- **Enforces limits** on every input, so a small file cannot do
  disproportionate work.
- **Keeps uploads out of storage.** The HTTP server converts in memory and
  never writes your file to a volume. Uploads are never stored.
- **Keeps active HTML out of the Markdown.** Extracted text has its `<`
  escaped; Markdown passed through (`.md` files, notebook cells) loses
  `<script>`, `<iframe>` and similar elements, `on*=` handlers and
  `javascript:` URLs. Anyone rendering the output as HTML should still
  sanitise it. See [HTML in the Markdown](output.md#html-in-the-markdown).
- **Logs no content.** The server writes one line per request (method, path,
  status, duration, request ID), never a file name or content.

## Limits

Defaults are generous for a laptop and safe for a server. Each can be set with
an environment variable.

| Limit | Default | Variable |
| --- | --- | --- |
| File size | 50 MB | `PAPYRUS_MAX_FILE_BYTES` |
| PDF pages | 2,000 | `PAPYRUS_MAX_PDF_PAGES` |
| Slides | 1,000 | `PAPYRUS_MAX_SLIDES` |
| Spreadsheet rows / columns | 20,000 / 256 | `PAPYRUS_MAX_SHEET_ROWS`, `PAPYRUS_MAX_SHEET_COLS` |
| Table cells | 1,000,000 | `PAPYRUS_MAX_TABLE_CELLS` |
| CSV rows | 50,000 | `PAPYRUS_MAX_CSV_ROWS` |
| Archive members / expansion ratio / expanded size | 500 / 200 / 400 MB | `PAPYRUS_MAX_ARCHIVE_MEMBERS`, `PAPYRUS_MAX_ARCHIVE_RATIO`, `PAPYRUS_MAX_ARCHIVE_BYTES` |
| Extracted assets | 500 | `PAPYRUS_MAX_ASSETS` |
| Time per conversion | none (the hosted service sets one) | `PAPYRUS_MAX_SECONDS`, or `--max-seconds` |

The time budget is checked between PDF pages and between archive members, so
it stops a long document, not a single slow step; run untrusted files in a
worker you can kill if you need a hard ceiling.

A tripped limit is a clear error (`file_too_large`, `limit_exceeded`; see
[errors](errors.md)), not a crash. What each limit does when it trips is in
[Configuration](configuration.md).

## Hosting it yourself

Set `PAPYRUS_API_KEY` so only callers with the key can convert (send it as
`x-papyrus-key`), and `PAPYRUS_RATE_LIMIT_PER_MINUTE` to cap each visitor.
Put the server behind your own TLS. See [Docker](docker.md).

## Papyrus Cloud

Papyrus Cloud is the hosted converter. Uploads are never stored. The link
trick, which converts a public document URL, fetches only public http(s)
addresses on ports 80 and 443, re-checks every redirect, caps size and time,
and caches each link's result for 24 hours. See [Papyrus Cloud](cloud.md).

## Reporting a vulnerability

Report it privately through GitHub's private vulnerability reporting, not a
public issue: <https://github.com/abhichat85/papyrus/security/advisories/new>.
Include the version (`papyrus --version`), the interface (CLI, Python, HTTP,
MCP or Docker) and steps to reproduce. The full policy, with what is in and
out of scope, is in
[SECURITY.md](https://github.com/abhichat85/papyrus/blob/main/SECURITY.md).

## Read next

- [Configuration](configuration.md) — every limit and server guard, with its default.
- [Docker](docker.md) — run the engine as a non-root, read-only container.
- [Claims ledger](claims.md) — every public claim, with its evidence.
