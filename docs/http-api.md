# HTTP API

Papyrus Core ships an HTTP server: post a file, get Markdown, chunks or the
Document IR back, from any language.

Start it (it needs the `[api]` extra):

```sh
papyrus serve --port 8787
```

It listens on `127.0.0.1:8787` by default (`--host` changes that). Every
example here uses `http://localhost:8787`. Interactive OpenAPI docs are at
`/docs` (ReDoc at `/redoc`, the schema at `/openapi.json`). With
`PAPYRUS_API_KEY` set they are turned off and answer `404 not_found`, so a
private engine does not advertise its API; Papyrus Dev keeps them on.

## Convert a file

`POST /v1/convert` takes one file as the multipart field `file` and returns
JSON with the Markdown, the detected format, a `sha256`, `warnings` and the
extracted `assets`:

```bash
curl -F file=@report.pdf http://localhost:8787/v1/convert
```

Choose the shape of the response with `response_format`: `json` (the
default), `markdown` (the bare Markdown, `text/markdown`) or `bundle` (a zip):

```bash
curl -F file=@report.pdf -F response_format=markdown http://localhost:8787/v1/convert
curl -F file=@report.pdf -F response_format=bundle -o report-papyrus.zip http://localhost:8787/v1/convert
```

The bundle is named `<stem>-papyrus.zip` and holds `<stem>.md`,
`<stem>.json` (the [Document IR](IR.md)), `assets/`, `<stem>.chunks.jsonl`
when chunks were asked for, and `manifest.json`. The stem is the file name
without its last extension, made safe for every platform: a file called
`manifest.pdf` becomes `manifest-document`, so it can never overwrite
`manifest.json`. Before that, the server replaces spaces and any character
outside `A-Z a-z 0-9 . _ -` in the uploaded name with `_`, so
`Annual Report.pdf` gives `Annual_Report.md`; the CLI keeps the original
name.

Other form fields: `frontmatter`, `page_anchors`, `images`
(`extract | reference | placeholder | omit`), `tables` (`pipe | html | csv`),
`chunk`, `chunk_size`, `spreadsheet_values` (`displayed | stored`) and `ocr`.

### include=

`include` adds extras to the JSON response, all from the same parse, so you
never pay for two conversions. It takes a comma-separated list:

| Value | Adds |
| --- | --- |
| `chunks` | `chunks`: heading-aware chunks with page citations |
| `compare` | `baseline`, `recovered` and `headline`: naive extraction against Papyrus |
| `ir` | `ir`: the full [Document IR](IR.md) |
| `manifest` | `manifest`: what was converted, how, and what came out |

```bash
curl -F file=@report.pdf -F include=chunks,manifest http://localhost:8787/v1/convert
```

Anything else in `include` is a `400`.

## The other endpoints

| Endpoint | Purpose |
| --- | --- |
| `POST /v1/chunk` | one file to chunks ready for an embedding job (`chunk_size`, `chunk_overlap`) |
| `POST /v1/compare` | naive extraction and Papyrus, side by side |
| `POST /v1/detect` | identify a file without converting it |
| `POST /v1/inspect` | detect, plus `pages` and `billable_pages_estimate` (null when the format has no pages) |
| `GET /v1/formats` | every supported format |
| `GET /health` | liveness (also `/v1/health`) |

```bash
curl -F file=@report.pdf http://localhost:8787/v1/chunk
curl -F file=@report.pdf http://localhost:8787/v1/inspect
curl -F file=@report.pdf http://localhost:8787/v1/detect
curl http://localhost:8787/v1/formats
curl http://localhost:8787/health
```

`GET /v1/formats` returns `formats` (each format id this engine converts,
with the parser that reads it) and its `count`, `max_file_bytes`, `version`,
and the 1.0 support matrix: `families`, one object per row of the
[formats table](formats.md) (`family`, `status`, `status_label`, `formats`,
`extensions`, `media_types`, `limits`, `notes`), and `statuses`, what each
status means. Formats Papyrus recognises only to refuse (legacy Office, audio,
video) appear in `families`, not in `formats`. `papyrus formats` and the MCP
tool `list_supported_formats` show the same matrix.

## Pages

Every `convert` and `chunk` response carries `X-Papyrus-Pages`, the number of
pages that conversion counts. Papyrus counts pages for a PDF, slides for a
deck, one page per 500 words (at least one) for everything else, and the sum
of the members for a ZIP. `POST /v1/inspect` gives the cheap version before
you convert, without parsing the content: `pages` is the file's own count,
and `billable_pages_estimate` stops each document at the page or slide limit,
as a conversion would.

```bash
curl -s -D - -o /dev/null -F file=@report.pdf http://localhost:8787/v1/convert
```

## Request IDs

Every response has an `X-Request-Id` header. Send your own (1 to 64
characters of `A-Za-z0-9._-`) to match a request to your logs; anything else
is replaced with a generated ID.

```bash
curl -H "X-Request-Id: nightly-job-42" -F file=@report.pdf http://localhost:8787/v1/detect
```

## Errors

Every non-2xx response has one shape:

```json
{"error": "No parser for format 'doc'.", "code": "unsupported_format", "detail": null, "request_id": "3f2b..."}
```

`request_id` equals the `X-Request-Id` header; quote it when you report a
problem. The codes (`bad_request`, `unsupported_format`, `parse_error`,
`file_too_large`, `limit_exceeded`, `unauthorized`, `rate_limited`,
`internal`, and more) and their HTTP statuses are listed in
[errors](errors.md).

## Limits and guards

Locally the ceilings are 50 MB and 2,000 pages; `PAPYRUS_MAX_FILE_BYTES` and
`PAPYRUS_MAX_PDF_PAGES` change them. Set `PAPYRUS_API_KEY` and every `POST`
to `/v1/*` must send it as `x-papyrus-key`; set
`PAPYRUS_RATE_LIMIT_PER_MINUTE` to cap requests per visitor. Uploads are
never stored: the server converts them in memory. Every setting is in
[Configuration](configuration.md).

## Read next

- [Errors](errors.md) — every error code, with its status.
- [Output package](output.md) — what the bundle ZIP holds.
- [Docker](docker.md) — run the same server in a container.
