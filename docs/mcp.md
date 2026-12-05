# MCP

The Papyrus MCP server lets an agent read the PDF, the deck and the
spreadsheet, not just `.txt` and `.md`. It runs on your machine over stdio
and ships with Papyrus Core; the MCP SDK is a core dependency, so there is no
extra to install.

## The five tools

| Tool | Use it to |
| --- | --- |
| `inspect_document` | See what a file is and what reading it would cost, without returning its text. |
| `convert_document` | Read a file as Markdown. Long documents come back in slices; the footer gives the exact next call. |
| `convert_to_file` | Write the Markdown to disk, for large files and folders, so it stays out of the context window. |
| `convert_to_chunks` | Get heading-aware chunks with page numbers, for a retrieval index. |
| `list_supported_formats` | List every format Papyrus reads. |

> **Note:** OCR is off by default. A scanned PDF or an image still converts,
> with a warning (a PDF warns when at least half its pages have no text; an
> image gives a placeholder). The three convert tools accept `ocr=true` to read
> scanned pages and images. It runs locally and needs `papyrus-engine[ocr]` and
> the Tesseract program; if either is missing you get one warning, not a
> failure. The command line does the same with `papyrus convert --ocr`.

**OCR through MCP.** Install Tesseract on the machine (`brew install
tesseract` or `apt install tesseract-ocr`), then add the OCR extra to the
server line. `uvx` builds its own environment, so the extra has to be in the
line, not installed afterwards:

```sh
claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus" papyrus-mcp
```

Once published, that line is `claude mcp add papyrus -- uvx --from "papyrus-engine[ocr]" papyrus-mcp`. In a JSON host config, use
`"papyrus-engine[ocr] @ git+https://github.com/abhichat85/papyrus"` as the
`--from` value. Without OCR, the default line above stays the shortest way in.

## Claude Code

PyPI is not live yet, so the line uses the GitHub source:

```sh
claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

Once `papyrus-engine` is published the line becomes
`claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp`. Nothing to
install first: `uvx` fetches it on the first call. There is also a skill that
tells Claude Code when to use each tool; see
[Claude Code guide](guides/mcp-claude-code.md).

Tested on: pending

## Claude Desktop

Add the server to `claude_desktop_config.json` (Settings, Developer, Edit
Config), then restart Claude Desktop:

```json
{
  "mcpServers": {
    "papyrus": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/abhichat85/papyrus", "papyrus-mcp"]
    }
  }
}
```

Tested on: pending

## Cursor

Add the same server to `.cursor/mcp.json` in a project, or `~/.cursor/mcp.json`
for every project:

```json
{
  "mcpServers": {
    "papyrus": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/abhichat85/papyrus", "papyrus-mcp"]
    }
  }
}
```

Tested on: pending

## VS Code

Add it to `.vscode/mcp.json`. VS Code uses `servers`, not `mcpServers`:

```json
{
  "servers": {
    "papyrus": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/abhichat85/papyrus", "papyrus-mcp"]
    }
  }
}
```

Tested on: pending

## Any other host

Point it at the command `uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp`
(`uvx --from papyrus-engine papyrus-mcp` once published). It speaks MCP over
stdio. `examples/mcp_check.py` starts the server and asserts it offers
exactly these five tools; CI runs it.

## Read next

- [Papyrus in Claude Code](guides/mcp-claude-code.md) — the server, the skill and a first request, step by step.
- [Troubleshooting](troubleshooting.md) — what to check when a host shows no Papyrus tools.
- [Formats](formats.md) — every format the tools read.
