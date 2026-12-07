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
| `list_supported_formats` | List what Papyrus reads, by format family and status, and what it refuses. |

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

## Output names

`convert_to_file` names its outputs the way `papyrus convert <folder> -o`
does, so the same tree gives the same files: each path under the folder is
flattened into its stem (`sub/sample.txt` becomes `sub-sample.md`), and if
two files would share a stem the extension and then a counter are added
(`sample.csv` and `sample.txt` give `sample.md` and `sample-txt.md`).
[Output package](output.md#stems) has the rest of the stem rules.

## Errors and slices

A call that does nothing useful returns a tool error (`isError: true`), so
the host and the agent can tell it from a result: a path that is not a file,
a file Papyrus cannot convert (legacy Office, audio, video, a corrupt or
password-protected file), and a path refused by `PAPYRUS_MCP_ROOT`. A
`convert_to_file` batch where some files fail still succeeds and lists the
failures; it is an error only when nothing was converted.
`inspect_document` answers `"convertible": false`, with the reason, for a
file it can identify but not convert.

`convert_document` and `convert_to_chunks` return at most `max_chars`
characters (default 20,000; a smaller value than 1,000 is raised to 1,000).
An `offset` past the end returns a note with the document's length.

## What the server can touch

The server runs as you, so it can read any file you can read, and it writes
wherever a tool call asks. An agent decides those paths, and a document it
read can try to steer it. Two guards:

- **`PAPYRUS_MCP_ROOT`.** Set it to a directory and every path a tool reads
  or writes must resolve inside it, after `~` is expanded and symlinks are
  followed. A path outside it, a `..` that climbs out, or a symlink that
  points outside it is refused with a tool error, and a folder batch skips
  (and lists) any file whose real path is outside it. Unset, nothing is
  confined.
- **No silent overwrite.** `convert_to_file` and `convert_to_chunks`
  (`save_to=`) never replace an existing file, or write through an existing
  symlink, unless the call passes `overwrite=true`. `convert_to_file` lists
  what it left alone; `convert_to_chunks` returns a tool error.

To confine the server to one project in Claude Code:

```sh
claude mcp add --env PAPYRUS_MCP_ROOT="$PWD" papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

In a JSON host config, put `"PAPYRUS_MCP_ROOT": "/path/to/project"` in the
server's `"env"`.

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

Tested on: Claude Code 2.1.273 on macOS, 7 December 2026, with the line above: the server connected, and an agent called `list_supported_formats`, `inspect_document` and `convert_document` on a Word file.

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

Tested on: not yet in Claude Desktop. The same server entry is verified in Claude Code and Cursor.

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

Tested on: Cursor agent CLI 2026.01.28 on macOS, 7 December 2026, with this `.cursor/mcp.json`: the server loaded after approval and listed its five tools. A signed-in agent run is still to do.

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

Tested on: not yet in VS Code. The same server entry is verified in Claude Code and Cursor.

## Any other host

Point it at the command `uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp`
(`uvx --from papyrus-engine papyrus-mcp` once published). It speaks MCP over
stdio. `examples/mcp_check.py` starts the server and asserts it offers
exactly these five tools; CI runs it.

## Read next

- [Papyrus in Claude Code](guides/mcp-claude-code.md) — the server, the skill and a first request, step by step.
- [Troubleshooting](troubleshooting.md) — what to check when a host shows no Papyrus tools.
- [Formats](formats.md) — every format the tools read.
