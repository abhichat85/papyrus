# Troubleshooting

The problems people hit first, the message each one prints, and the fix.

Each entry starts with what you see. Messages are quoted as Papyrus prints
them; numbers and file names will be your own. For the HTTP error codes, see
[Errors](errors.md).

## Installing

### `pip install papyrus-engine` finds nothing

```text
ERROR: No matching distribution found for papyrus-engine
```

Check the name is `papyrus-engine`, and that your Python is 3.11 or newer:
pip lists only the releases your Python can install. To install from GitHub
instead, use `pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"`.

### pip says the Python version is wrong

```text
ERROR: Package 'papyrus-engine' requires a different Python: 3.10.12 not in '>=3.11'
```

Papyrus needs Python 3.11 or newer. Make the virtual environment with a newer
Python (`python3.12 -m venv .venv`) and install again.

### `papyrus: command not found`

The package is installed in an environment that is not active, or pip put its
scripts in a folder that is not on your `PATH`. Activate the virtual
environment you installed into (`source .venv/bin/activate`), then check:

```sh
python -m pip show papyrus-engine
```

### `papyrus serve` asks for the API extra

```text
Install the API extra: uv pip install 'papyrus-engine[api]'
```

The HTTP server is an extra. Install it with the server's dependencies:

```sh
pip install "papyrus-engine[api]"
```

## Converting

### A legacy Office file is refused

```text
Legacy binary Office format (.doc/.xls/.ppt). Convert it to the OOXML equivalent (.docx/.xlsx/.pptx) first — `soffice --headless --convert-to docx <file>` does this locally.
```

Papyrus recognises `.doc`, `.xls` and `.ppt` files but does not convert
them. Save the file as `.docx`, `.xlsx` or `.pptx` in Word, Excel,
PowerPoint or LibreOffice, or use the `soffice` line in the message (it
names `xlsx` for a `.xls` and `pptx` for a `.ppt`), then convert the new
file. Over HTTP this is `415 unsupported_format`.

### A PDF is password-protected

```text
PDF is password-protected.
```

Papyrus does not take passwords. Remove the password in a PDF tool you trust
and convert that copy. Over HTTP this is `422 parse_error`.

### A scanned PDF comes out empty

```text
4 of 4 pages had no extractable text — this looks like a scanned PDF. Run locally with OCR (Papyrus Core: CLI `--ocr`, MCP `ocr=true`, or `ocr` on your own `papyrus serve`); the hosted services do not run OCR.
```

The pages are pictures of text, so there is no text inside the file to read.
Turn on OCR in Papyrus Core: install the `[ocr]` extra and Tesseract (see
[Installation](installation.md#tesseract-for-ocr)), then:

```sh
papyrus convert scan.pdf -o out/ --ocr
```

An image file gives the same advice as `Image has no text layer.` Papyrus
Cloud and Papyrus Dev do not run OCR.

### OCR is on but nothing is read

```text
OCR needs `papyrus-engine[ocr]` and the Tesseract program, and runs only in Papyrus Core on your machine, not on Papyrus Cloud or Papyrus Dev.
```

Either the `[ocr]` extra or the Tesseract program is missing. The conversion
still succeeds, without the text from the scanned pages. Check both:

```sh
python -c "import pytesseract"
tesseract --version
```

Install whichever fails: the extra with pip, Tesseract with
`brew install tesseract` or `sudo apt-get install tesseract-ocr`.

### An audio or video file is refused

```text
Audio and video are not supported in Papyrus 1.0 ('talk.mp3' is audio/mpeg). Transcribe it first (with Whisper, for example) and convert the transcript.
```

Papyrus recognises audio and video (`.mp3`, `.wav`, `.m4a`, `.aac`, `.flac`,
`.ogg`, `.opus`, `.mp4`, `.mov`, `.mkv`, `.webm`, `.avi`) by their content
or extension and refuses them. The CLI exits with code 1, the HTTP API
returns `415 unsupported_format`, and the MCP tools return an error. Run a
speech-to-text tool first and convert its transcript.

### A binary file is refused

```text
'data.bin' is a binary file, not a format Papyrus reads (no known file signature or extension). See `papyrus formats` for what it converts.
```

No parser recognises the file, and its bytes are not text, so Papyrus
refuses it rather than return stray characters. It fails the same way as
an audio file (exit code 1, `415 unsupported_format`). Inside a ZIP, such a
member is listed with its type and size and marked "Not converted". See
[Formats](formats.md) for what Papyrus reads.

### A spreadsheet shows 5% where I wanted 0.05

Papyrus converts what a cell displays, as a reader sees it. For the stored
values, pass `--stored-values` on the command line, or
`spreadsheet_values="stored"` in Python and on the HTTP API.

### A sheet is missing

```text
Skipped hidden sheet 'Workings'.
```

Hidden sheets are left out unless you ask for them: `--hidden-sheets` on the
command line, `include_hidden_sheets=True` in Python.

### The file is empty

```text
File is empty.
```

The file has zero bytes, often a download or an export that did not finish.
Get the file again.

## Limits

### The file is too large

```text
File is 62,914,560 bytes; the limit is 52,428,800 (raise PAPYRUS_MAX_FILE_BYTES, or pass --max-mb on the command line, to change it).
```

Papyrus Core takes files up to 50 MB by default. Set `PAPYRUS_MAX_FILE_BYTES`
(in bytes) to raise it for the CLI, the Python library, the MCP server and the
HTTP server, or pass `--max-mb` for one command-line run:

```sh
papyrus convert huge.pdf -o out/ --max-mb 200
```

The HTTP server answers `413 file_too_large`. Papyrus Cloud takes files up to
4 MB and Papyrus Dev up to 10 MB on its Free plan; for anything larger, run
Papyrus Core.

### A long PDF stops early

```text
PDF has 2400 pages; stopped at 2000.
```

Papyrus Core reads the first 2,000 pages of a PDF by default, and says so. Raise
the ceiling with `PAPYRUS_MAX_PDF_PAGES`. Decks (`PAPYRUS_MAX_SLIDES`), sheets
(`PAPYRUS_MAX_SHEET_ROWS`) and CSV files (`PAPYRUS_MAX_CSV_ROWS`) stop the same
way, with their own warnings. Every limit is listed in
[Configuration](configuration.md).

Papyrus Cloud reads the first 40 pages of a PDF. Papyrus Dev refuses a
document over its 50 pages per document with `413 too_many_pages` rather than
convert part of it; split the document and send the parts.

### A conversion runs out of time

```text
Converted the first 120 of 400 pages; the time limit of 60 s was reached.
```

`PAPYRUS_MAX_SECONDS` is set, and the conversion stopped where it got to. A ZIP
says the same with files instead of pages, and Office files and EPUBs with
paragraphs, slides, sheets or chapters. Raise the budget (`--max-seconds`
on the command line, for one run), or set it to `0` for none. On Papyrus Dev the same situation is `504 timeout`, billed 0 pages:
send the document in parts.

### A ZIP is refused

```text
Compression ratio 1000:1 exceeds the 200:1 limit — refusing a likely zip bomb.
```

The archive expands far past its size, as zip bombs do. If you trust it,
raise `PAPYRUS_MAX_ARCHIVE_RATIO` (and `PAPYRUS_MAX_ARCHIVE_BYTES` if it
expands past the 400 MB default). Over HTTP this is `422 limit_exceeded`.

DOCX, PPTX, XLSX and EPUB files are ZIP archives too, and get the same
check: the same message, naming the part (`word/document.xml`) whose ratio
is too high. Only the markup they hold (XML, XHTML) is judged by its ratio,
and only parts over 1 MB; images are not, so a mostly white scan is fine.

A ZIP member larger than `PAPYRUS_MAX_FILE_BYTES` is skipped with
`Skipped: expands to …, over the … per-file limit`, and the other files
still convert.

## Running the HTTP server

### The port is in use

```text
ERROR:    [Errno 48] error while attempting to bind on address ('127.0.0.1', 8787): address already in use
```

Another process, often an earlier `papyrus serve`, holds the port (Linux
reports `Errno 98`). Stop it, or use another port:

```sh
lsof -i :8787
papyrus serve --port 8788
```

### Another machine or container cannot reach the server

`papyrus serve` listens on `127.0.0.1` by default, which only answers on the
same machine. Pass `--host 0.0.0.0` to listen on every interface, and set
`PAPYRUS_API_KEY` first; see [Configuration](configuration.md#http-server).

### Every request gets 401

```json
{"error": "Missing or wrong API key.", "code": "unauthorized", "detail": null, "request_id": "3f2b..."}
```

`PAPYRUS_API_KEY` is set on the server, so every `POST` to `/v1/*` must send
the same value in the `x-papyrus-key` header. On Papyrus Dev, send your key
as described in [Keys](dev/keys.md).

### Requests get 429

```json
{"error": "Too many conversions — try again in 12 seconds.", "code": "rate_limited", "detail": null, "request_id": "3f2b..."}
```

`PAPYRUS_RATE_LIMIT_PER_MINUTE` is set. Wait the seconds in the `Retry-After`
header, or raise the limit. Papyrus Dev's own limits are in
[Limits](dev/limits.md).

### A request gets 400 Invalid request

The upload must be the multipart field named `file`:
`curl -F file=@report.pdf http://localhost:8787/v1/convert`. The `detail`
field names the field that was missing or wrong.

## Agents and MCP

### The agent host shows no Papyrus tools

The host could not start the server. In order:

- **Is `uvx` installed?** The standard setup runs `uvx`, which comes with
  [uv](https://docs.astral.sh/uv/). Run `uvx --version` in a terminal.
- **Can the host find it?** Desktop apps do not always see your shell's
  `PATH`. Put the full path from `which uvx` in the host's config as the
  `command`.
- **Did the host reload?** Claude Desktop and Cursor read their config at
  start: restart them after an edit. In Claude Code, `claude mcp list` shows
  whether the server connected.
- **Does the server start?** Run the line from the config yourself. It should
  wait silently for input; stop it with Ctrl+C.

```sh
uvx --from papyrus-engine papyrus-mcp
```

The first start downloads and builds the package, so it can take a while.

### The agent says "Not a file"

```text
Not a file: /Users/you/report.pdf
```

The path does not point at a file on the machine running the server. A
relative path is resolved against the server's working directory, which the
host chooses, so give the agent an absolute path.

### OCR through MCP does nothing

`uvx` builds its own environment, so the `[ocr]` extra has to be in the
server's line, and Tesseract has to be installed on the machine. See
[MCP](mcp.md).

## Still stuck

Open an issue at <https://github.com/abhichat85/papyrus/issues> with the
version (`papyrus --version`), the interface you used and the message you saw.
Over HTTP, include the `request_id` from the error. Report a security problem
privately instead, as [Security](security.md#reporting-a-vulnerability)
describes.

## Read next

- [Errors](errors.md) — every HTTP error code, with its status and meaning.
- [Configuration](configuration.md) — every limit and server setting, with its default.
- [Formats](formats.md) — what Papyrus reads, and what it refuses.
