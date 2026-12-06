# Papyrus in CI

Convert documents on every push: keep a Markdown copy of your Word, Excel
and PDF sources in the repo, or build the chunks for a search index. Papyrus
Core is deterministic, so the output only changes when the document does.

## Convert in a pipeline

```bash
papyrus convert docs/ -o out/ --recursive
papyrus convert report.pdf --chunk -o out/
```

Both write `.md` files (and `report.chunks.jsonl`) under `out/`. With many
files, a file Papyrus cannot read is reported with a cross on its line and the
rest still convert; the command fails only when no file converts. To make one
file mandatory, check its output exists:

```bash
test -s out/report.md && test -s out/report.chunks.jsonl
```

To see what a file is before you convert it, `papyrus inspect` prints the
detected format, page count and warnings:

```bash
papyrus inspect contract.docx
```

## GitHub Actions

PyPI is not live yet, so install from source:

```yaml
name: documents
on: [push]
jobs:
  convert:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
      - run: papyrus convert docs/ -o out/ --recursive
      - uses: actions/upload-artifact@v4
        with:
          name: markdown
          path: out/
```

Once `papyrus-engine` is published, the install step is
`pip install papyrus-engine`.

## Tips

- Pin the version you tested with so the output stays the same between runs.
- Scanned pages need OCR (`--ocr`, `papyrus-engine[ocr]` and the Tesseract
  program, `sudo apt-get install tesseract-ocr` on Ubuntu runners).
- Spreadsheets convert displayed values (`5%`) by default; pass
  `--stored-values` for the underlying number (`0.05`).
- To convert through a server instead, start `papyrus serve` and use the
  [HTTP API](../http-api.md).

## Read next

- [CLI reference](../cli.md) — every flag `papyrus convert` takes.
- [Output package](../output.md) — what lands in `out/`, and how files are named.
- [Configuration](../configuration.md) — limits to raise for big documents in a pipeline.
