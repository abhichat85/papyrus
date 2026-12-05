# CLI reference

This page is generated from `papyrus --help` and each subcommand's `--help`
by `scripts/render_cli_docs.py`; CI fails if it is out of date. For task-led
examples, start with the [quickstart](quickstart.md).

Output names follow the input: `papyrus convert report.pdf -o out/` writes
`out/report.md`. A second file with the same stem is written as
`report-pdf.md`, then `report-2.md`.

## papyrus

```text
 Usage: papyrus [OPTIONS] COMMAND [ARGS]...

 Universal document ingestion — any file in, agent-ready Markdown out.

╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --version        <bool>  Print the version and exit.                                             │
│ --help           <bool>  Show this message and exit.                                             │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Commands ───────────────────────────────────────────────────────────────────────────────────────╮
│ convert  Convert files to Markdown.                                                              │
│ inspect  Identify a file and report what conversion would produce.                               │
│ formats  List every supported format.                                                            │
│ serve    Run the HTTP API.                                                                       │
│ version  Print the version.                                                                      │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## papyrus convert

```text
 Usage: papyrus convert [OPTIONS] {paths}...

 Convert files to Markdown.

╭─ Arguments ──────────────────────────────────────────────────────────────────────────────────────╮
│ *    paths...      <list[Path]>  Files or directories to convert. [required]                     │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --out            -o                       <path>  Write a bundle here instead of stdout.         │
│ --recursive      -r                       <bool>  Descend into directories.                      │
│ --chunk                                   <bool>  Also emit heading-aware chunks.jsonl.          │
│ --chunk-size                              <int>   Target characters per chunk. [default: 1200]   │
│ --chunk-overlap                           <int>   Characters carried between chunks.             │
│                                                   [default: 120]                                 │
│ --ir                                      <bool>  Also write the Document IR as JSON.            │
│ --frontmatter        --no-frontmatter     <bool>  YAML provenance header. [default: frontmatter] │
│ --images                                  <str>   extract | reference | placeholder | omit       │
│                                                   [default: reference]                           │
│ --page-anchors       --no-page-anchors    <bool>  Emit <!-- papyrus:page N -->.                  │
│                                                   [default: page-anchors]                        │
│ --tables                                  <str>   pipe | html | csv [default: pipe]              │
│ --ocr                                     <bool>  OCR scanned pages and images (needs            │
│                                                   Tesseract).                                    │
│ --hidden-sheets                           <bool>  Include hidden spreadsheet sheets.             │
│ --stored-values                           <bool>  Spreadsheets: stored values (0.05) instead of  │
│                                                   displayed (5%).                                │
│ --max-mb                                  <int>   Per-file size ceiling. [default: 50]           │
│ --quiet          -q                       <bool>  Suppress the summary.                          │
│ --help                                    <bool>  Show this message and exit.                    │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## papyrus formats

```text
 Usage: papyrus formats [OPTIONS]

 List every supported format.

╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## papyrus inspect

```text
 Usage: papyrus inspect [OPTIONS] {path}

 Identify a file and report what conversion would produce.

╭─ Arguments ──────────────────────────────────────────────────────────────────────────────────────╮
│ *    path      <path>  File to identify and profile. [required]                                  │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --show        <int>   Lines of Markdown to preview. [default: 20]                                │
│ --help        <bool>  Show this message and exit.                                                │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## papyrus serve

```text
 Usage: papyrus serve [OPTIONS]

 Run the HTTP API.

╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --host          <str>   [default: 127.0.0.1]                                                     │
│ --port          <int>   [default: 8787]                                                          │
│ --reload        <bool>                                                                           │
│ --help          <bool>  Show this message and exit.                                              │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## papyrus version

```text
 Usage: papyrus version [OPTIONS]

 Print the version.

╭─ Options ────────────────────────────────────────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.                                                │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
```
