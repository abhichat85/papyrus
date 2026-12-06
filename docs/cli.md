# CLI reference

Every `papyrus` command, argument and option, with its default.

This page is generated from the `papyrus` command definitions by
`scripts/render_cli_docs.py`; CI fails if it is out of date. For task-led
examples, start with the [quickstart](quickstart.md). Every command also
accepts `--help`.

Output names follow the input: `papyrus convert report.pdf -o out/` writes
`out/report.md`. A second file with the same stem is written as
`report-pdf.md`, then `report-2.md`.

## papyrus

Universal document ingestion — any file in, agent-ready Markdown out.

```text
papyrus [OPTIONS] COMMAND [ARGS]...
```

| Option | What it does |
| --- | --- |
| `--version` | Print the version and exit. |
| `--help` | Show help and exit. |

| Command | What it does |
| --- | --- |
| `convert` | Convert files to Markdown. |
| `formats` | List the formats Papyrus reads, and the ones it refuses. |
| `inspect` | Identify a file and report what conversion would produce. |
| `serve` | Run the HTTP API. |
| `version` | Print the version. |

## papyrus convert

Convert files to Markdown.

```text
papyrus convert [OPTIONS] PATHS...
```

| Argument or option | Type | Default | What it does |
| --- | --- | --- | --- |
| `paths` | list of path | required | Files or directories to convert. |
| `--out`, `-o` | path |  | Write here instead of stdout: a directory (created if needed), or a file name ending in .md when converting one file. |
| `--recursive`, `-r` | flag | off | Descend into directories. |
| `--chunk` | flag | off | Also write heading-aware chunks.jsonl (needs -o). |
| `--chunk-size` | int | `1200` | Target characters per chunk. |
| `--chunk-overlap` | int | `120` | Characters carried between chunks. |
| `--ir` | flag | off | Also write the Document IR as JSON (needs -o). |
| `--frontmatter`, `--no-frontmatter` | flag | on | YAML provenance header. |
| `--images` | str | `reference` | extract \| reference \| placeholder \| omit |
| `--page-anchors`, `--no-page-anchors` | flag | on | Emit `<!-- papyrus:page N -->`. |
| `--tables` | str | `pipe` | pipe \| html \| csv |
| `--ocr` | flag | off | OCR scanned pages and images (needs Tesseract). |
| `--hidden-sheets` | flag | off | Include hidden spreadsheet sheets. |
| `--stored-values` | flag | off | Spreadsheets: stored values (0.05) instead of displayed (5%). |
| `--max-mb` | int |  | Per-file ceiling in MB (default: PAPYRUS_MAX_FILE_BYTES, else 50). |
| `--max-seconds` | int |  | Time budget per file in seconds, 0 for none (default: PAPYRUS_MAX_SECONDS, else none). |
| `--quiet`, `-q` | flag | off | Suppress the summary. |

## papyrus formats

List the formats Papyrus reads, and the ones it refuses.

```text
papyrus formats [OPTIONS]
```

No arguments or options.

## papyrus inspect

Identify a file and report what conversion would produce.

```text
papyrus inspect [OPTIONS] PATH
```

| Argument or option | Type | Default | What it does |
| --- | --- | --- | --- |
| `path` | path | required | File to identify and profile. |
| `--show` | int | `20` | Lines of Markdown to preview. |

## papyrus serve

Run the HTTP API.

```text
papyrus serve [OPTIONS]
```

| Argument or option | Type | Default | What it does |
| --- | --- | --- | --- |
| `--host` | str | `127.0.0.1` | Interface to listen on; 0.0.0.0 to accept connections from other machines. |
| `--port` | int | `8787` | Port to listen on. |
| `--reload` | flag | off | Restart when the source changes (development). |

## papyrus version

Print the version.

```text
papyrus version [OPTIONS]
```

No arguments or options.

## Read next

- [Quickstart](quickstart.md) — the commands in order, on a real file.
- [Configuration](configuration.md) — the environment variables behind the limits.
- [Output package](output.md) — what `-o out/` writes, and how files are named.
