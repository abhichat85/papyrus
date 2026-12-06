# Output package

What Papyrus Core writes when you ask for files rather than Markdown on
stdout: the CLI's `-o out/` folder and the HTTP server's bundle ZIP.

Both name their files by the same stem rules (see [Stems](#stems)), with one
difference: the HTTP server first makes the uploaded file name safe, so
spaces and any character outside `A-Z a-z 0-9 . _ -` become `_`
(`Annual Report.pdf` gives `Annual_Report.md`), while the CLI keeps the
original name (`Annual Report.md`).

## CLI: `-o out/`

```bash
papyrus convert report.pdf --chunk --ir -o out/
```

| File | When |
|---|---|
| `out/report.md` | always: the Markdown |
| `out/report.chunks.jsonl` | with `--chunk`: heading-aware chunks, one JSON object per line |
| `out/report.json` | with `--ir`: the [Document IR](IR.md) |
| `out/assets/` | when images are extracted (`--images extract`) |

The CLI writes no `manifest.json`. Converting a folder flattens each path
into its stem (`a/b/c.pdf` becomes `a-b-c`); if two files would share a
stem, the extension and then a counter are added, so nothing is
overwritten.

## HTTP: `response_format=bundle`

```bash
curl -F file=@report.pdf -F response_format=bundle -o report-papyrus.zip http://localhost:8787/v1/convert
```

The ZIP is named `<stem>-papyrus.zip` and holds:

| File | When |
|---|---|
| `<stem>.md` | always: the Markdown |
| `<stem>.json` | always: the [Document IR](IR.md) |
| `<stem>.chunks.jsonl` | when chunks were asked for (`chunk=true` or `include=chunks`) |
| `assets/` | when images are extracted (`images=extract`) |
| `manifest.json` | always: the conversion summary and the list of files in the ZIP |

## Stems

The stem is the file name without its last extension, made safe on every
platform:

```text
report.pdf      ->  report
manifest.pdf    ->  manifest-document   (never overwrites manifest.json)
con.docx        ->  con_                (Windows device names get "_")
draft. .pdf     ->  draft               (trailing dots and spaces dropped)
```

An empty stem becomes `document`.

## Read next

- [The Papyrus Document IR](IR.md) — what `report.json` holds.
- [CLI reference](cli.md) — the flags that decide what goes in the folder.
- [HTTP API](http-api.md) — `response_format=bundle` and `include=`.
