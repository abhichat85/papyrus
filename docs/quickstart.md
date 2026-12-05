# Quickstart

Convert your first document with Papyrus Core, the open-source engine behind
every Papyrus product. It is deterministic: no LLM runs during conversion, so
the same file always gives the same Markdown, and your files stay on your
machine.

## Install

PyPI is not live yet, so install from source:

```sh
pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
```

Once `papyrus-engine` is published, `pip install papyrus-engine` becomes the
line. Extras: `[api]` for the HTTP server, `[ocr]` for scanned pages (needs
the Tesseract program on the host), `[langchain]` and `[llamaindex]` for the
[framework integrations](integrations.md).

Check it:

```bash
papyrus --version
```

## Convert a file

```bash
papyrus convert report.pdf
```

The Markdown goes to stdout. To write a package instead, give a folder with
`-o`:

```bash
papyrus convert report.pdf --chunk -o out/
```

That writes `out/report.md` (a YAML provenance header and
`<!-- papyrus:page N -->` anchors) and `out/report.chunks.jsonl`:
heading-aware chunks, each with its `heading_path` and page numbers. Add
`--ir` for the [Document IR](IR.md) as `out/report.json`. Extracted images
go in `out/assets/`.

Convert a whole folder, or see what a file is before converting it:

```bash
papyrus convert docs/ -o out/ --recursive
papyrus inspect contract.docx
```

## Where next

- Every flag: [CLI reference](cli.md).
- From Python: [Python](python.md).
- Over HTTP: [HTTP API](http-api.md).
- For an agent: [MCP](mcp.md).
- What is supported: [Formats](formats.md).
