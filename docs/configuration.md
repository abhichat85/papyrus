# Configuration

Every environment variable Papyrus Core reads, with its default and what it
changes.

Papyrus has no configuration file. What the Markdown looks like is chosen per
conversion, with [CLI flags](cli.md), `ConvertOptions` in
[Python](python.md) or form fields on the [HTTP API](http-api.md). The
resource limits and the server's guards are environment variables, read when
the process starts. A variable that is unset, or not a whole number, falls
back to its default.

## Resource limits

Every input is treated as hostile, so each kind of work has a ceiling. The
CLI, the Python library, the MCP server and the HTTP server all read these.

| Variable | Default | What happens at the limit |
| --- | --- | --- |
| `PAPYRUS_MAX_FILE_BYTES` | `52428800` (50 MB) | The file is refused with `file_too_large`. On the command line, `--max-mb` overrides it for one run. |
| `PAPYRUS_MAX_PDF_PAGES` | `2000` | The PDF stops at that page, with a warning. |
| `PAPYRUS_MAX_SLIDES` | `1000` | The deck stops at that slide, with a warning. |
| `PAPYRUS_MAX_SHEET_ROWS` | `20000` | The sheet is cut at that row, with a warning. |
| `PAPYRUS_MAX_SHEET_COLS` | `256` | Columns past it are left out. |
| `PAPYRUS_MAX_TABLE_CELLS` | `1000000` | A workbook stops reading cells once it has this many, across all its sheets, with a warning. |
| `PAPYRUS_MAX_CSV_ROWS` | `50000` | A CSV, TSV or JSON Lines file is cut at that row or record, with a warning. |
| `PAPYRUS_MAX_ARCHIVE_MEMBERS` | `500` | A ZIP converts that many files and skips the rest, with a warning. |
| `PAPYRUS_MAX_ARCHIVE_RATIO` | `200` | A ZIP that expands more than this many times its size is refused as a likely zip bomb (`limit_exceeded`). |
| `PAPYRUS_MAX_ARCHIVE_BYTES` | `419430400` (400 MB) | A ZIP that expands past this is refused (`limit_exceeded`); archives nested inside it share the same allowance, and conversion stops with a warning when they reach it. A DOCX, PPTX, XLSX or EPUB that expands past it is refused too. |
| `PAPYRUS_MAX_ASSETS` | `500` | Image extraction stops at that many images. |
| `PAPYRUS_MAX_SECONDS` | `0` (no limit) | The conversion stops where it got to, with a warning: a PDF at the page it reached, a ZIP at the file it reached, and a Word document, deck, workbook or EPUB at the paragraph, slide, sheet or chapter it reached. |

ZIPs inside ZIPs are followed three levels deep, and JSON is rendered 64
levels deep (deeper values are left out with a warning; a file nested more
than 512 levels deep is shown verbatim); both limits are fixed.

> **Note:** Papyrus Core sets no time budget by default, because a huge
> local PDF is a legitimate job. The hosted service sets one. Locally, set
> `PAPYRUS_MAX_SECONDS`, or pass `--max-seconds` on the command line. The
> budget is cooperative: it is checked between PDF pages and between archive
> members, so a single slow page, or a format with no pages, runs to the end.
> Run untrusted files in a worker you can kill if you need a hard ceiling.

> **Note:** On the command line, `--max-mb` overrides
> `PAPYRUS_MAX_FILE_BYTES` and `--max-seconds` overrides `PAPYRUS_MAX_SECONDS`
> for one run. Without them, the CLI reads the variables like the Python
> library, the MCP server and the HTTP server do.

Raise a limit for one run:

```sh
PAPYRUS_MAX_PDF_PAGES=5000 papyrus convert big-report.pdf -o out/
```

In Python, set limits per conversion instead of through the environment:

```python
from papyrus import convert, ConvertOptions, Limits

options = ConvertOptions(limits=Limits(max_pdf_pages=500, max_seconds=120))
result = convert("report.pdf", options)
print(result.warnings)
```

## HTTP server

These apply to `papyrus serve` and the Docker image. Both guards are off
unless you set them, so local use needs neither.

| Variable | Default | What it does |
| --- | --- | --- |
| `PAPYRUS_API_KEY` | unset (no key) | Every `POST` to `/v1/*` must send this value in the `x-papyrus-key` header, or it gets `401 unauthorized`. The `GET` endpoints stay open, except `/docs`, `/redoc` and `/openapi.json`, which answer `404`. |
| `PAPYRUS_RATE_LIMIT_PER_MINUTE` | `0` (no limit) | Requests a minute per visitor. Past it, `429 rate_limited` with a `Retry-After` header. The count is kept per worker process, so the real ceiling is higher than the figure and only approximate. |

A visitor is the connection's address. A proxy that sends the right
`PAPYRUS_API_KEY` can name the visitor in an `x-papyrus-client` header
instead, so a rate limit behind a proxy still applies per person.

The address and port are flags, not variables: `papyrus serve --host 0.0.0.0
--port 8787`. The default host, `127.0.0.1`, only answers on this machine.

```sh
PAPYRUS_API_KEY="$(openssl rand -hex 32)" PAPYRUS_RATE_LIMIT_PER_MINUTE=20 papyrus serve --port 8787
```

## Docker image

| Variable | Default | What it does |
| --- | --- | --- |
| `PORT` | `8787` | The port the engine listens on. Container hosts such as Cloud Run set it. |
| `WEB_CONCURRENCY` | `1` | Worker processes. Conversion is CPU-bound and handles one document at a time per process, so set it to the number of vCPUs. |

Every variable above works in the image too. See [Docker](docker.md).

## A public deployment, as an example

The engine behind Papyrus Cloud runs from `deploy/cloudrun.sh` with:

```text
WEB_CONCURRENCY=2
PAPYRUS_MAX_FILE_BYTES=4194304
PAPYRUS_MAX_PDF_PAGES=40
PAPYRUS_MAX_SECONDS=40
PAPYRUS_MAX_ARCHIVE_MEMBERS=100
PAPYRUS_RATE_LIMIT_PER_MINUTE=20
PAPYRUS_API_KEY=<from Secret Manager>
```

Small ceilings and a time budget below the platform's request timeout mean
every request answers in time; the key and the rate limit mean the engine can
only be called through the site.

## Hosted service only

`PAPYRUS_HOSTED`, `PAPYRUS_REQUEST_TIMEOUT` and `DATABASE_URL` turn the server
into the hosted Papyrus Dev service, with per-account keys and plans. Leave
them unset when you run Papyrus yourself.

## Read next

- [CLI reference](cli.md) — every flag that changes the Markdown.
- [Security](security.md) — why each limit exists, and how to report a problem.
- [Troubleshooting](troubleshooting.md) — what each limit looks like when you hit it.
