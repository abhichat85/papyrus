# Changelog

All notable changes to Papyrus are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] — 2026-12-06

### Added

- `papyrus-engine` is on PyPI: `pip install papyrus-engine`, and
  `uvx --from papyrus-engine papyrus-mcp` for the MCP server. Installing from
  GitHub still works for the development version.
- The MCP tools `convert_document`, `convert_to_file` and `convert_to_chunks` take an optional
  `ocr` argument (default false), so an agent can act on a "re-run with OCR" warning. Without
  `papyrus-engine[ocr]` and Tesseract it gets the same clear warning as the CLI, not a crash.
- A claims ledger (`docs/claims.md`) that lists every public statement next to its evidence,
  checked in CI by `scripts/claims_check.py`, which also fails when a figure no longer matches
  `bench/RESULTS.md` or the support matrix.
- `scripts/check_privacy_evidence.py`, which fails when a statement on `/privacy` cites code that
  has moved, and `scripts/launch_check.sh`, a live check of the deployed site's headers and
  links that never prints a key.
- The benchmark harness runs Marker (fast and balanced modes) and MinerU on the same GitHub
  Actions runner as every other tool, adds a scanned-PDF row and per-page speed, survives a tool
  that hangs or crashes, and reports each failure with where it was raised. Hand-written
  analysis moved to `bench/ANALYSIS.md`.
- The site's navigation shows "Dashboard" instead of "Sign in" for a signed-in visitor, from a
  small cookie that carries no identity.
- A LangChain document loader (`papyrus.integrations.langchain.PapyrusLoader`) and a
  LlamaIndex reader (`papyrus.integrations.llamaindex.PapyrusReader`), installed with the
  `langchain` and `llamaindex` extras. Each chunk becomes one document with its heading path,
  page and checksum as flat metadata.
- A Claude Code skill (`integrations/claude-code/skills/papyrus/`) that teaches Claude when to
  use Papyrus's MCP tools.
- Developer documentation in `docs/` (quickstart, CLI reference generated from the CLI, Python,
  HTTP API, MCP, Docker, output package, formats, security, cloud, dev, integrations and
  guides), with every shell command run in CI, and a Fumadocs docs app in `docs-site/`
  (not yet deployed).
- `/formats` and ten `/convert/[format]` pages on the site, generated from the support matrix,
  and four new demo samples (HTML, CSV, JSON and EPUB).
- Analytics events for the conversion funnel that never carry file names, URLs, domains or
  content; `/privacy` lists each one.
- A `/sponsor` page and clearly labelled sponsor placements on link results and format pages,
  empty until a sponsor exists. Sponsor content never appears in converted output, the CLI,
  MCP or the API.
- `scripts/deploy_site.sh`, which rebuilds the samples, deploys the site and checks it live.
- The homepage leads with the converter and Papyrus's positioning; every claim links to its
  evidence.
- `papyrus --version`, alongside the existing `papyrus version` command.
- Versioned Document IR 1.0 with `schema_version`, a JSON Schema
  (`docs/ir.schema.json`) and a reference (`docs/IR.md`).
- The format support matrix as data, enforced by tests.
- Manifest fields for the engine and parser versions, the source checksum, the
  options used and the outputs produced.
- Cheap page counting for every format; archives total their members' pages.
- `ConversionResult.stopped_early`, set when the time budget cuts a conversion
  short.
- One HTTP error shape with request IDs, and a published list of error codes
  (`docs/errors.md`). Send your own `X-Request-Id` to correlate with your logs.
- `GET /v1/health` and `POST /v1/inspect` on the HTTP server.
- `include=ir,manifest` on `/v1/convert`, and an `X-Papyrus-Pages` response
  header.
- A large-document profile and benchmark (`bench/PROFILE.md`), plus fixtures for
  EPUB, XML and long financial PDFs.
- A single request log line per request on stderr, which never records file
  names or content.
- The site is now three products on one site, Papyrus Core, Papyrus Cloud and Papyrus Dev, with
  `/core`, `/cloud`, `/dev` and `/pricing` pages, a shared nav and footer, and
  icons throughout.
- `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, issue forms and a pull
  request template.
- A batch converter in Papyrus Cloud at `/convert`: drop several files and they
  convert one at a time, each with its own status, waiting out rate limits and
  keeping a failure with the file that caused it. Each finished file downloads
  as `.md`, "Download all" gives a ZIP of every Markdown file, and "Download
  package" gives the same agent package the Papyrus Core engine writes.
- `/benchmark`, `/changelog`, `/privacy`, `/terms` and `/security` pages on the
  site, rendered from the repository's own documents, and `/llms.txt` for
  coding agents.
- Parsers from other packages: register one in the `papyrus.parsers`
  entry-point group and Papyrus Core loads it after the built-in parsers. A
  plugin that fails to load is skipped with a warning.
- Runnable `examples/` (a folder converter and an MCP check), run in CI on every
  change.
- A restructured README in which every command shown is checked in CI.
- A wheel and source distribution that are ready for PyPI; CI builds both and
  smoke-tests the wheel.
- Papyrus Dev private beta (request access; the Free plan is the only plan):
  - `ConversionResult.truncated`, `summary()["truncated"]` and `metadata.truncated` in the IR,
    set when a page or slide limit stops a document.
  - An optional hosted layer, installed with the `hosted` extra
    (`pip install "papyrus-engine[hosted]"`, which adds psycopg) and switched on only by
    `PAPYRUS_HOSTED=1`; with it off the engine imports no database driver and writes nothing.
    It adds `pap_live_` API keys and a gate on `/v1`: key, rate (10 requests a minute),
    monthly quota (1,000 billable pages), 10 MB file size, an upload deadline, and three Free
    conversions at once (a request finding none free gets `429 busy`).
  - Billable-page billing, reported in `X-Papyrus-Pages`. Usage is recorded before the response
    (waiting at most 2 s) as numbers and codes only, and kept 90 days. Documents over 50 pages are refused with
    `413 too_many_pages` before converting; a conversion cut short by the page limit (`413`) or
    the time budget (`504`) is billed 0. `/v1/formats` reports the plan's file limit when hosted.
  - A Postgres schema with `scripts/migrate.py`; founder scripts `scripts/invite.py`,
    `scripts/dev_stats.py` and `scripts/smoke_api.sh`; `deploy/cloudrun-api.sh` and
    `deploy/DEV-BETA.md`.
  - Site: GitHub sign-in (`/signin`) and a `/dashboard` with usage, keys (shown once, revocable),
    recent calls, access requests and account deletion; a Sign in link on phones; `/dev` leads to
    "Request access"; `/pricing` shows the Dev figures from the plan. The privacy page describes
    Papyrus Dev accounts.
- Papyrus Dev documentation: getting access and keys (`docs/dev/keys.md`), the
  Free plan's limits and how pages are counted (`docs/dev/limits.md`), and an
  API reference rendered from the API's OpenAPI document
  (`docs/dev/api-reference.md`, checked in CI). The examples read the address
  and key from `$PAPYRUS_DEV_URL` and `$PAPYRUS_DEV_KEY` and run in CI against
  the hosted gate on an in-memory store.
- `python -m papyrus` runs the CLI. `papyrus convert -o report.md` (one input) writes that
  Markdown file, with its chunks, IR and assets beside it.
- `GET /v1/formats` adds `families` (the 1.0 support matrix: family, status, status label,
  extensions, media types, limits, notes) and `statuses`. `papyrus formats` and the MCP tool
  `list_supported_formats` show the same matrix.
- HTTP error codes `not_found` (404) and `method_not_allowed` (405).
- `NotAFileError`, raised by `convert()` for a missing path: both a `ParseError` and a
  `FileNotFoundError`.
- IR: a paragraph with `metadata.line_breaks` renders each newline as a hard line break.

### Changed

- Same file, same output: the Markdown frontmatter no longer carries `converted_at`, so two
  conversions of the same bytes are byte-identical. The timestamp stays in `manifest.json`.
- Audio and video (`.mp3`, `.wav`, `.m4a`, `.aac`, `.flac`, `.ogg`, `.opus`, `.mp4`, `.mov`, `.mkv`,
  `.webm`, `.avi`, recognised by content or extension) and binary files no parser recognises are
  refused with `unsupported_format` (CLI exit 1, HTTP 415, an MCP tool error) instead of being
  returned as stray printable characters.
- `papyrus formats`, `list_supported_formats` and `GET /v1/formats` list the support matrix, not
  the internal parser registry; `formats` in the API response no longer includes `binary`,
  `unknown` or formats Papyrus only refuses.
- `papyrus inspect` and `papyrus formats` print to stdout; errors and progress stay on stderr.
- The CLI prints file names, paths and hints as written: `report[draft].pdf` and
  `'papyrus-engine[api]'` are no longer eaten as Rich markup.
- `--chunk` or `--ir` without `-o` is a usage error (exit 2) instead of being ignored.
- CSV and TSV: a first row of distinct, non-empty text cells is the header even when
  `csv.Sniffer` misses it (every column text).
- Plain text keeps its line breaks, a `.log` becomes one code block line for line, and `.srt` and
  `.vtt` subtitles become one paragraph per cue with its timing.
- PDF: running headers and footers are only looked for in the top and bottom tenth of a page, in
  a font no bigger than body text, and never empty a page, so templated pages keep their text.
- MCP: a missing, unsupported or unreadable file, and a batch that converts nothing, return a
  tool error (`isError: true`); an `offset` past the end returns a note.
- HTTP: `/docs`, `/redoc` and `/openapi.json` answer 404 when `PAPYRUS_API_KEY` is set (they
  stay on for `papyrus serve` without a key and for Papyrus Dev) and load pinned Swagger UI and
  ReDoc versions; `chunk_size` must be positive and `chunk_overlap` not negative (400); each
  request is logged once (uvicorn's access log is off in `papyrus serve` and the container).
- `ConvertOptions` raises `ValueError` for an unknown `images`, `table_format` or
  `spreadsheet_values`, or a non-positive `chunk_size`.
- The legacy Office hint says `--convert-to xlsx` for `.xls` and `pptx` for `.ppt`.
- A line of document text that looks numbered is escaped as `2\.`, not `\2.`, which showed the
  backslash.
- The README's links are absolute and its diagram is plain text, so both work on PyPI.
- Packaging: `Development Status :: 5 - Production/Stable`; the sdist no longer ships `tests/`;
  `typer` is held below 0.28, whose help prints type names beside every option.
- Site and docs analytics go to PostHog instead of Vercel Web Analytics, without `posthog-js`:
  the site posts anonymous events through its own `/ingest` path, with no cookie, no browser
  storage, no person profile and an id that lasts one page load. Page views keep only the reduced
  page path. Nothing is sent until `NEXT_PUBLIC_POSTHOG_KEY` is set. `/privacy` says so.
- An Excel cell holding a very large integer under a percent or other number format shows in
  scientific notation instead of failing its sheet. (A cell of over 4,300 digits is still refused
  by Python's integer limit, which stays in place, and drops only its own sheet with a warning.)
- A negative value that rounds to zero keeps its sign in Excel numbers, as Excel shows it
  (-0.4 under `0` is `-0`).
- An Excel cell holding NaN converts as an empty cell instead of the text `nan`.
- **Excel numbers keep their formatting.** A cell shown as `$1,234.50` or `#,##0.00` in Excel
  now converts with its thousands separators and decimals, rounded half away from zero as Excel
  does (2.5 with format `0` is 3). Huge or non-finite values fall back to General formatting
  instead of failing the sheet.
- The site sends `Referrer-Policy` and `X-Content-Type-Options: nosniff`, and its in-site links
  no longer carry a converted address, so analytics never receives one in a page URL or referrer.
- The hosted limits shown on `/formats`, `/pricing` and `/terms` come from one source, and the
  `/terms` and homepage limit wording match the Free plan and the site's actual 40-page demo limit.
- Dependency updates (vitest, vite) that clear all known advisories in `web/`.
- `docs/errors.md` is corrected to the codes the API returns, including the hosted ones
  (`unauthorized`, `key_revoked`, `rate_limited`, `quota_exceeded`, `file_too_large`,
  `too_many_pages`, `busy`, `timeout`).
- **HTTP error bodies.** Every non-2xx response now has the shape
  `{"error", "code", "detail", "request_id"}`. For the existing 4xx paths the
  human-readable message moved from `detail` to `error`; `detail` is now `null`
  or carries context (for example the field-level message). Clients that read
  `detail` must read `error` instead.
- **Request validation failures** (a missing or invalid field, an empty upload)
  now return `400` with code `bad_request` instead of FastAPI's `422`. `422`
  remains for `parse_error` and `limit_exceeded`. Unknown routes return `404`
  and wrong methods `405`, in the same error shape.
- Package file names: a file named `manifest.pdf` (or any `manifest.*`) no longer overwrites
  `manifest.json`, and Windows device names (such as `con` or `nul`) get a trailing `_`. The site's "Download
  package" follows the same rules.
- **PowerPoint speaker notes in the Document IR.** A slide's notes are now a quote block whose
  text is the plain notes, with `metadata.role = "speaker_notes"`; before, the text began with
  the Markdown label `**Speaker notes:**`. IR consumers that matched on that prefix must read
  the role instead. The Markdown output is unchanged: the renderer adds the label.
- `papyrus.compare` reads EPUB as text for its naive baseline, instead of the archive's bytes.
- Long PDFs no longer time out or stall the hosted demo.
- The package version has one source of truth.
- CORS is the outermost layer, so error responses carry CORS headers.
- A ZIP's page count (`/v1/inspect`, and the hosted check before converting) includes a member
  named `.pdf` with junk before its `%PDF` header, and a member over the file size limit, as the
  conversion does.
- `/v1/inspect`'s `billable_pages_estimate` stops each document at the page or slide limit, so
  it matches `X-Papyrus-Pages` for a document the limit cuts short; `pages` is still the file's own count.
- A conversion run inside another (`convert_bytes` within an outer time budget) no longer reports
  `stopped_early` because an earlier one stopped; the outer conversion still does.
- Word pictures sit where they appear in the document, with their alt text (a picture in a table
  cell follows its table), instead of being collected at the end under an "Embedded images"
  heading. A picture the body never points at still follows the body, with no heading.
- `docs/output.md` documents typography folding: curly quotes become straight, an en dash `-`,
  an em dash `--`, an ellipsis `...` and a no-break space a space, for stable tokens in search
  and LLM input. The original characters are not kept. The behaviour is unchanged.
- EPUB pictures are extracted as assets and linked where the chapter shows them. A picture that is
  not kept (missing from the book, a spacer under `min_asset_bytes`, too large, or an SVG) no
  longer leaves a link like `../images/map.png` to a file that was never written: it renders as
  `` `[image: alt]` ``, as in placeholder mode, or as its alt text inside running text.
- The MCP `convert_to_file` tool names a folder's outputs with the CLI's function
  (`papyrus.naming.output_stem`), so the same tree gives the same names: `sub/sample.txt` is
  `sub-sample.md` rather than a name from the file name alone, and `manifest` and Windows
  device names are made safe.

### Removed

- The retired Vercel-hosted engine files: `api/index.py`, the root `vercel.json`,
  `requirements.txt` and `.vercelignore`. The engine runs on Cloud Run.
- FastAPI's default `{"detail": ...}` error bodies and its `422` validation
  response, replaced by the error shape above.

### Security

- Small uploads that cost far more than their size:
  - A ZIP member larger than the per-file limit is skipped with a note instead of inflated, and
    archives nested inside an archive share one `PAPYRUS_MAX_ARCHIVE_BYTES` allowance. A 3.4 MB
    archive used to inflate a 190 MB member and peak at 2.5 GB of memory.
  - DOCX, PPTX, XLSX and EPUB files get the archive's zip-bomb checks before they are read: total
    expansion, and (except XLSX) the compression ratio of any XML or XHTML part over 1 MB. A
    135 KB `.docx` used to run for minutes.
  - Word paragraph styles are resolved once per document, not by scanning the style sheet for
    every paragraph: 20,000 paragraphs take 0.3 s instead of 20 s.
  - `PAPYRUS_MAX_SECONDS` is also checked between Word paragraphs, slides, sheets and EPUB
    chapters, not only PDF pages and archive members.
  - The hosted demo engine allows 32 MB of archive expansion and Papyrus Dev 80 MB, instead of
    the 400 MB default.
- Share links are signed only for a conversion the site itself just ran. `POST /api/share`,
  which signed any card a caller sent, is gone, so nobody can put their own text on a
  Papyrus-branded share page.
- The site now runs Next.js 16.4.6, outside the range of a critical advisory
  for Next.js 16.0.0–16.4.4 (remote code execution in `next/og`'s
  `ImageResponse`, GHSA-vcvr-r3jv-pc5j), and DOMPurify 3.5.0, which fixes
  several cross-site scripting advisories in 3.4.18 and earlier.
- Engine hardening after a security review of Papyrus Core:
  - Table cells longer than 64 characters are never treated as numbers, and the number pattern,
    the text and PDF list patterns and the PDF page-number pattern no longer backtrack
    quadratically. A spreadsheet cell of 60,000 digits used to hold a worker past any time
    budget; it now converts in milliseconds.
  - Active HTML no longer reaches the Markdown. Extracted text escapes every `<` that could open
    HTML, so a Word paragraph or an HTML `&lt;script&gt;` that says `<script>` stays text.
    Markdown passed through (`.md` files, notebook cells and outputs) loses `<script>`, `<style>`,
    `<iframe>`, `<object>`, `<embed>` and similar elements, `on*=` handlers and `javascript:` /
    `vbscript:` / non-image `data:` URLs, and keeps everything else. See
    [HTML in the Markdown](docs/output.md#html-in-the-markdown); renderers should still sanitise.
  - Notebook `text/html` outputs go through the HTML parser (a DataFrame becomes a Markdown table)
    instead of being passed through raw.
  - `javascript:` image sources in HTML and `javascript:` hyperlinks in Word are dropped, like
    `javascript:` links already were.
  - Archive members named with Windows separators (`..\..\win.ini`), drive letters, rooted or
    UNC paths, or a NUL byte are refused like `../` ones.
  - The MCP server takes `PAPYRUS_MCP_ROOT` to confine every read and write to one directory, and
    `convert_to_file` and `convert_to_chunks` take `overwrite` (default false): an existing file
    is no longer replaced silently. See [What the server can touch](docs/mcp.md#what-the-server-can-touch).
  - The HTTP server converts in a worker thread, so a slow document no longer stalls `/health`
    and every other request on the same process.
  - JSON nested more than 64 levels deep renders to that depth with a warning, and past 512 levels
    is shown verbatim, instead of hitting Python's recursion limit.
  - `papyrus convert --max-seconds` sets the time budget for one run. Core still sets none by
    default; the docs now say the budget is checked between PDF pages and archive members.

## [0.1.0]

First public build: the Document IR and Markdown renderer; parsers for PDF,
Word, PowerPoint, Excel, HTML, XML, EPUB, email, Jupyter notebooks, CSV, TSV,
JSON, JSON Lines, RTF, images (OCR behind an extra), ZIP archives and plain
text; heading-aware chunking; the `papyrus` CLI; the Python `convert` API; a
stateless HTTP server; the `papyrus-mcp` server; Docker; and a landing page
with a live converter.
