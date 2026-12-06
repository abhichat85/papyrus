# Quickstart

Convert your first document with Papyrus Core, the open-source engine behind
every Papyrus product. No LLM runs during conversion, so the same file always
gives the same Markdown, and your files stay on your machine.

## Convert your first file

1. **Install**

   PyPI is not live yet, so install from source:

   ```sh
   pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
   ```

   Once `papyrus-engine` is published, `pip install papyrus-engine` becomes
   the line. Extras: `[api]` for the HTTP server, `[ocr]` for scanned pages
   (needs the Tesseract program on the host), `[langchain]` and
   `[llamaindex]` for the [framework integrations](integrations.md).
   [Installation](installation.md) has the details.

2. **Check it**

   ```bash
   papyrus --version
   ```

3. **Convert a file**

   ```bash
   papyrus convert report.pdf
   ```

   The Markdown goes to stdout.

4. **Write a package**

   To write files instead, give a folder with `-o`:

   ```bash
   papyrus convert report.pdf --chunk -o out/
   ```

   That writes `out/report.md` (a YAML provenance header and
   `<!-- papyrus:page N -->` anchors) and `out/report.chunks.jsonl`:
   heading-aware chunks, each with its `heading_path` and page numbers. Add
   `--ir` for the [Document IR](IR.md) as `out/report.json`. Extracted images
   go in `out/assets/`.

## Convert a folder, or look first

Convert a whole folder, or see what a file is before converting it:

```bash
papyrus convert docs/ -o out/ --recursive
papyrus inspect contract.docx
```

## Read next

- [Choose your interface](interfaces.md) — the same engine from Python, an agent, a server or the hosted products.
- [CLI reference](cli.md) — every command and flag.
- [Formats](formats.md) — what Papyrus reads, and how.
