# Papyrus skill for Claude Code

A Claude Code skill that teaches Claude when to use Papyrus's MCP tools to
read PDFs, Office files, HTML, EPUB, email, notebooks and archives.

## Install

Add the MCP server:

```sh
claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

PyPI is not live yet, so that line installs from source. Once `papyrus-engine`
is published, the line becomes `claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp`.

To read scanned pages and images (`ocr=true`), the machine also needs the
Tesseract program (`brew install tesseract` or `apt install tesseract-ocr`),
and the line takes the OCR extra:

```sh
claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus" papyrus-mcp
```

Once published, that line is `claude mcp add papyrus -- uvx --from "papyrus-engine[ocr]" papyrus-mcp`.

Copy the skill for all your projects:

```sh
mkdir -p ~/.claude/skills
cp -R skills/papyrus ~/.claude/skills/
```

Or for one project only:

```sh
mkdir -p .claude/skills
cp -R skills/papyrus .claude/skills/
```

Run both from this directory (`integrations/claude-code`). Claude Code picks
the skill up on its next start.

Scanned PDFs and images need OCR. The MCP tools take `ocr=true`, and the CLI
takes `--ocr`; both need `papyrus-engine[ocr]` and the Tesseract binary on the
machine, and both run locally:

```sh
papyrus convert FILE -o out/ --ocr
```
