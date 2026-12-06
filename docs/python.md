# Python

Papyrus Core is a library first; the CLI, the HTTP server and the MCP server
are thin layers over it.

```sh
pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
```

(`pip install papyrus-engine` once it is published.)

## Convert a file

```python
from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True, images="extract"))

result.markdown          # str
result.document.blocks   # the IR: headings, tables, lists, code
result.chunks            # heading-aware chunks with page citations
result.warnings          # list[str]: what Papyrus could not do for you
result.write("out/")     # .md + .chunks.jsonl + assets/
```

`result.document` is the [Document IR](IR.md), the one structure every
parser produces and every renderer reads. Parsers never emit Markdown.

## Convert bytes

When the file is not on disk, pass bytes and a file name. The name is a hint:
detection reads magic bytes first.

```python
from papyrus import Converter

converter = Converter()
data = open("report.pdf", "rb").read()
result = converter.convert_bytes(data, "report.pdf")
print(result.detection.format, len(result.markdown))
```

A `Converter` is reusable and thread-safe once constructed.

## Chunks

```python
from papyrus import convert, ConvertOptions

chunks = convert("report.pdf", ConvertOptions(chunk=True, chunk_size=800)).chunks
for chunk in chunks:
    print(chunk.index, " > ".join(chunk.heading_path), chunk.pages, chunk.text[:60])
```

## Errors

Every failure is a `PapyrusError`; its subclasses say what went wrong.

```python
from papyrus import convert, PapyrusError

try:
    convert("ancient.doc")
except PapyrusError as exc:
    print(type(exc).__name__, exc)
```

A legacy `.doc`, `.xls` or `.ppt` raises an error that says to save it as
`.docx`, `.xlsx` or `.pptx` first. See [Formats](formats.md).

A path that is missing or is not a file raises `NotAFileError`, which is
both a `PapyrusError` and a `FileNotFoundError`, so either `except` catches
it. An option value `ConvertOptions` does not know (`images="sideways"`,
`table_format="markdown"`, a `chunk_size` of 0) raises `ValueError` when
the options are built.

## Options

`ConvertOptions` takes the same choices as the CLI flags: `frontmatter`,
`page_anchors`, `images` (`extract`, `reference`, `placeholder`, `omit`),
`table_format` (`pipe`, `html`, `csv`), `chunk`, `chunk_size`,
`chunk_overlap`, `ocr`, `include_hidden_sheets` and `spreadsheet_values`
(`displayed` or `stored`). Resource limits (file size, pages, archive
expansion) live in `Limits` and can be set with `PAPYRUS_MAX_*` environment
variables; [Configuration](configuration.md) lists them.

For LangChain and LlamaIndex, see [Integrations](integrations.md).

## Read next

- [The Papyrus Document IR](IR.md) — the structure behind `result.document`.
- [Integrations](integrations.md) — the LangChain loader and the LlamaIndex reader.
- [Errors](errors.md) — every error code, and what it means.
