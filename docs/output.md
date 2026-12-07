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
| `out/assets/` | when the document has images, unless `--images omit` |

`--chunk` and `--ir` write files, so they need `-o`; without it the command
stops with a usage error (exit code 2) rather than drop them.

If `-o` ends in `.md` and you convert one file, it names the Markdown file
itself: `papyrus convert report.pdf -o notes/report.md` writes
`notes/report.md`, with `report.chunks.jsonl`, `report.json` and `assets/`
beside it when asked for. Several inputs need a directory.

The CLI writes no `manifest.json`. Converting a folder flattens each path
into its stem (`a/b/c.pdf` becomes `a-b-c`); if two files would share a
stem, the extension and then a counter are added, so nothing is
overwritten. The MCP `convert_to_file` tool names a folder's outputs the
same way.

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
| `assets/` | when the document has images, unless `images=omit` |
| `manifest.json` | always: the conversion summary and the list of files in the ZIP |

## Same file, same output

Converting the same bytes with the same options gives byte-identical
Markdown, IR and chunks, frontmatter included: the frontmatter records the
source (file name, format, size, sha256) and the document's own metadata,
never the time of the run. The only per-run values are in `manifest.json`:
`converted_at` (ISO-8601 UTC, to the second) and `duration_ms`. In a bundle,
every file except `manifest.json` is identical from run to run.

## HTML in the Markdown

Papyrus reads hostile files, and its Markdown is often rendered as HTML
later. Two rules keep active content out of it:

- **Document text is text.** Everything a parser extracts (paragraphs,
  headings, list items, table cells, captions, alt text) has every `<` that
  could open a tag, comment or autolink escaped as `\<`. A Word paragraph
  or an HTML `&lt;script&gt;` that *says* `<script>` stays readable text,
  and any CommonMark renderer shows it as `<script>`. Inline code is left
  as it is, since it renders literally anyway.
- **Markdown passed through keeps its HTML, minus the active parts.** A
  `.md` file and a notebook's Markdown cells and `text/markdown` outputs
  are passed through as written, except that Papyrus:
  - removes `<script>`, `<style>`, `<iframe>`, `<object>`, `<embed>`,
    `<frame>`, `<frameset>` and `<applet>` elements, with their content;
  - drops `on*=` event-handler attributes, and any attribute whose value
    carries a `javascript:`, `vbscript:` or `livescript:` URL, or a `data:`
    URL other than a PNG, JPEG, GIF, WebP, AVIF or BMP image;
  - points Markdown links, images and reference definitions with those
    targets at `#` (`[x](javascript:…)` becomes `[x](#javascript:…)`);
  - turns a `<` that does not open a complete tag into `&lt;`, so a tag
    cannot be completed by a renderer that splits lines differently.

  Benign HTML (`<br>`, `<sub>`, `<sup>`, `<details>`, tables) and fenced
  code blocks are kept exactly. Indented code is treated as prose, so
  active HTML inside it is removed too.
- **HTML sources become Markdown, not HTML.** HTML pages, EPUB chapters and
  a notebook's `text/html` outputs go through the HTML parser, so a pandas
  DataFrame becomes a Markdown table and nothing is passed through raw.
  Links and images whose URL uses one of the schemes above are dropped (the
  link text stays), and so are Word hyperlinks to them.

This is defence in depth, not a guarantee for a browser. **If you render
Papyrus output as HTML, still sanitise it** with your renderer's safe mode
or a sanitiser such as DOMPurify, bleach or nh3, as you would any Markdown
that came from a file someone else wrote.

## Typography

Text Papyrus extracts is folded to plain ASCII punctuation, so the same
words give the same tokens whichever editor typed them: a search for
`it's` finds a Word document's `it’s`, and an LLM or embedding model sees
one spelling instead of two. This is the default and there is no option to
turn it off.

| Character | Becomes |
|---|---|
| ‘ ’ curly single quotes (U+2018, U+2019) | `'` |
| “ ” curly double quotes (U+201C, U+201D) | `"` |
| – en dash (U+2013) | `-` |
| — em dash (U+2014) | `--` |
| … ellipsis (U+2026) | `...` |
| no-break space (U+00A0) | ` ` (a plain space) |

Before that, text is Unicode NFKC-normalised, which also turns ligatures
(`ﬁ` into `fi`), full-width letters and superscript digits (`x²` into
`x2`) into their plain forms.

The original characters are not kept, in the Markdown, the IR or the
chunks. The frontmatter's `sha256` identifies the source file if you need
them.

It applies to the text of PDF, Word, PowerPoint, Excel, HTML and EPUB
prose, email, RTF, XML and plain-text files. It does not apply to
Markdown passed through, notebook Markdown cells, code (source files, logs
and `<pre>` blocks), CSV and TSV cells, or JSON values: those keep their
characters exactly.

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
- [Security](security.md) — limits, and how hostile input is handled.
