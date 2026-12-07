# The Papyrus Document IR

Every parser writes a `Document`; every renderer reads one. The IR is the
contract between them.

You get it from:

- Python: `result.document.to_dict()` or `result.document.to_json()`
- CLI: the `.json` file written next to the Markdown
- HTTP: `POST /v1/convert` with `include=ir`

The machine-readable description is [`ir.schema.json`](ir.schema.json)
(JSON Schema, draft 2020-12). A test validates the IR of every fixture
against it, so the schema and the engine can't drift apart.

## Versioning

`schema_version` is the first key of every document. It is `"1.0"` today.

- **Additive changes keep 1.x.** A new block `metadata` key, a new
  document `metadata` key or a new optional field is a minor change.
  Readers must ignore keys they don't know; the schema allows them.
- **Removing or renaming anything means 2.0.** So does changing a
  field's type or the shape of a block's `content`.

## Document

```json
{
  "schema_version": "1.0",
  "title": "Single column",
  "source": {
    "filename": "single-column.csv",
    "media_type": "text/csv",
    "format": "csv",
    "size_bytes": 42,
    "sha256": "4eae52ad63041d9b7d5b81462543fc0ce2aa3088934de63eebdf8f59887ced5a"
  },
  "metadata": {"delimiter": ",", "rows": 2, "columns": 1},
  "blocks": [
    {
      "type": "table",
      "content": {"rows": [["first observation"], ["second observation"]], "header": ["note"], "caption": null}
    }
  ],
  "assets": [],
  "warnings": []
}
```

| Key | Type | Meaning |
|---|---|---|
| `schema_version` | string | The IR version, `"1.0"` |
| `title` | string or null | From the format's own metadata, else the file name |
| `source` | SourceInfo | Where the bytes came from (below) |
| `metadata` | object | Format-specific facts: `pages`, `slides`, `sheets`, `author`, ... `truncated` is `true` when a page or slide limit stopped a PDF, deck or archive member early |
| `blocks` | Block[] | The content, in reading order |
| `assets` | Asset[] | Extracted binaries (the bytes are not in the JSON) |
| `warnings` | string[] | Anything degraded, skipped or truncated |

### SourceInfo

| Key | Type | Meaning |
|---|---|---|
| `filename` | string | The sanitised file name |
| `media_type` | string | Detected media type |
| `format` | string | Papyrus format id: `pdf`, `docx`, `xlsx`, ... |
| `size_bytes` | integer | Input size |
| `sha256` | string | Hex SHA-256 of the input bytes |

### Asset

| Key | Type | Meaning |
|---|---|---|
| `asset_id` | string | Referenced by an image block's `metadata.asset_id` |
| `filename` | string | Name it is written under in the bundle |
| `media_type` | string | For example `image/png` |
| `bytes` | integer | Size of the binary |
| `width`, `height` | integer or null | Pixel size, when known |

## Blocks

Every block has `type` and `content`. `level` appears only on headings.
`metadata` appears when it has something to say. Common keys: `page`
(1-based, on paged formats), `slide`, `sheet`, `anchor`, `member` (inside
an archive), `cell` (notebooks).

The examples below are real output from the test fixtures.

### heading

`content` is the text; `level` is 1 to 6.

```json
{"type": "heading", "content": "Deep nesting", "level": 1}
```

### paragraph

```json
{"type": "paragraph", "content": "Back to prose."}
```

A newline inside `content` is a soft wrap and renders as one line, unless
`metadata.line_breaks` is `true`: then each newline is a hard line break
(rendered as a backslash at the end of the line). Plain-text files and
subtitle cues use it, so their lines stay lines.

### list

`content` is a list of items; each item has `text`, and optionally
`children` (nesting) and `checked` (task lists). `metadata.ordered` says
whether it is numbered.

```json
{
  "type": "list",
  "content": [
    {"text": "Level 1 bullet", "children": [{"text": "Level 2 bullet", "children": [{"text": "Level 3 bullet"}]}]},
    {"text": "Level 4 bullet"},
    {"text": "Level 5 bullet"}
  ],
  "metadata": {"ordered": false}
}
```

### table

`content` has `rows` (lists of strings), `header` (a list, or null for
headerless data) and `caption` (or null). Rows may be ragged in the IR;
the renderer pads them.

```json
{
  "type": "table",
  "content": {
    "rows": [
      ["2026-01-15", "$1234.5", "7.5%", "first"],
      ["2026-02-20T14:30:00", "-$890", "12.0%", "negative"],
      ["2026-03-01", "$0", "0.0%", ""]
    ],
    "header": ["Date", "Amount", "Rate", "Note"],
    "caption": null
  }
}
```

### code

`metadata.lang` is the language, or `""` when unknown.

```json
{"type": "code", "content": "print('hello')", "metadata": {"cell": 1, "lang": "python"}}
```

### quote

```json
{"type": "quote", "content": "Open with the retrieval failure story.", "metadata": {"page": 2, "role": "speaker_notes"}}
```

PPTX speaker notes are a `quote` with `metadata.role == "speaker_notes"` and plain
text content; the Markdown renderer adds the `**Speaker notes:**` label.

### image

`content` is the alt text. `metadata.src` is where the image lives
(a URL, or a path in the bundle's asset folder); `metadata.asset_id`
points into `assets` when the binary was extracted. An empty `src`
means the parser saw an image but did not keep it (an EPUB picture that
is missing from the book, too small or too large): the renderer shows
`` `[image: alt]` ``, as in placeholder mode, and links to nothing. The example is
the first block of `tests/fixtures/hard/photo.png` converted as-is.

```json
{"type": "image", "content": "Photo", "metadata": {"src": "assets/img-001-photo.png", "asset_id": "img-001"}}
```

### rule

A thematic break. `content` is null.

```json
{"type": "rule", "content": null}
```

### page_break

The start of a page or slide. `content` is null; `metadata.page` is the
1-based number and `metadata.label` the printed label, when it differs.

```json
{"type": "page_break", "content": null, "metadata": {"page": 2}}
```

### key_values

`content` maps names to string values: email headers, archive facts,
JSON leaves.

```json
{"type": "key_values", "content": {"Files": "6", "Uncompressed": "564 B"}}
```

### raw

Markdown passed through, the escape hatch. Used for content that already is
Markdown (a `.md` file, a notebook's Markdown cell) so it passes through as
written, except for active HTML (`<script>`, `on*=` handlers, `javascript:`
URLs), which is removed when the block is made and again when it is
rendered. See [HTML in the Markdown](output.md#html-in-the-markdown).

```json
{"type": "raw", "content": "Some prose."}
```

## Read next

- [Output package](output.md) — where the IR is written next to the Markdown.
- [Architecture](ARCHITECTURE.md) — where the IR sits between parsers and renderers.
- [Python](python.md) — reach the IR from code as `result.document`.
