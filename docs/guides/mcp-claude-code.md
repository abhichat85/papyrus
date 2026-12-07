# Papyrus in Claude Code

Give Claude Code a way to read PDFs, Word, PowerPoint, Excel, HTML and other
documents as clean Markdown, deterministically and with no LLM in the loop.
Papyrus Core runs on your machine; the file never leaves it.

## Set it up

1. **Add the MCP server**

   PyPI is not live yet, so use the GitHub source:

   ```sh
   claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
   ```

   Once `papyrus-engine` is published, the line becomes
   `claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp`. The five
   tools are `inspect_document`, `convert_document`, `convert_to_file`,
   `convert_to_chunks` and `list_supported_formats`; see [MCP](../mcp.md).

   To read scanned pages and images (`ocr=true`), the machine also needs the
   Tesseract program (`brew install tesseract` or `apt install tesseract-ocr`),
   and the line takes the OCR extra:

   ```sh
   claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus" papyrus-mcp
   ```

   Once published, that line is `claude mcp add papyrus -- uvx --from "papyrus-engine[ocr]" papyrus-mcp`.

2. **Add the skill (optional)**

   The skill tells Claude when to inspect first, when to write a large document
   to disk instead of reading it, and when to build chunks. Copy it from a clone
   of the repository:

   ```sh
   mkdir -p ~/.claude/skills/papyrus
   cp integrations/claude-code/skills/papyrus/SKILL.md ~/.claude/skills/papyrus/
   ```

   For one project only, use `.claude/skills/papyrus/` instead. Claude Code
   picks the skill up on its next start.

3. **Ask**

   In Claude Code: "Use papyrus to read ./report.pdf and summarise it."
   Claude calls `inspect_document` for the size, then `convert_document`, or
   `convert_to_file` for a long report. Long documents paginate, and the footer
   gives the exact next call.

## Scanned PDFs and images

OCR is off by default. Without it a PDF with no text layer warns (when at
least half its pages have no text) and an image gives a placeholder plus a
warning. Ask Claude to convert with `ocr=true` (every convert tool accepts it),
which needs `papyrus-engine[ocr]` and the Tesseract program on your machine;
if either is missing you get a warning instead of text. You can also run OCR
from the command line, then point Claude at the Markdown:

```sh
papyrus convert scan.pdf -o out/ --ocr
```

Tested on: Claude Code 2.1.273 on macOS, 7 December 2026: the server connected from step 1's line, and an agent called the Papyrus tools on a Word file.

## Read next

- [MCP](../mcp.md) — the five tools, and the setup for Claude Desktop, Cursor and VS Code.
- [Troubleshooting](../troubleshooting.md) — what to check when the tools do not appear.
