# Listing the MCP server

Do these after `papyrus-engine` is on PyPI: every directory below points
people at `uvx --from papyrus-engine papyrus-mcp`, and the official
registry refuses a package it cannot find.

## 1. Official MCP Registry

The registry reads `server.json` at the repo root and checks ownership via
the `mcp-name:` marker on the first line of `README.md` — that README is the
PyPI description, so the marker must be in the version that was uploaded.
`name` in `server.json`, the marker, and the GitHub account used to log in
must all agree (`io.github.abhichat85/...`).

```bash
brew install mcp-publisher
mcp-publisher validate          # checks server.json without publishing
mcp-publisher login github      # device code; approve at github.com/login/device
mcp-publisher publish
```

Keep `version` in `server.json` equal to the PyPI version on every release.

## 2. Directories that take a submission

| Where | How | Notes |
|---|---|---|
| PulseMCP | pulsemcp.com → Submit | Also ingests the official registry |
| mcp.so | mcp.so → Submit | GitHub URL is enough |
| Glama | glama.ai/mcp/servers → Add server | Indexes the GitHub repo; claim it after |
| Smithery | smithery.ai → Publish | Local stdio server; point it at the repo |
| awesome-mcp-servers | PR to github.com/punkpeye/awesome-mcp-servers | One line, alphabetical, in the files / document section |

## Copy

**Name:** Papyrus

**One line (≤100 chars):**
Read any document as clean Markdown: PDF, Word, PowerPoint, Excel, HTML and more. Runs locally.

**Short description:**
Papyrus gives an agent eyes on the files it cannot read: PDFs, decks,
spreadsheets, Word documents, EPUBs, email and notebooks. Tables keep their
headers, headings their levels, and every page an anchor you can cite. No
LLM in the conversion path, so the same file always gives the same
Markdown, and nothing leaves the machine. Long documents paginate instead
of flooding the context window, and `inspect_document` says what reading a
file will cost before the tokens are spent.

**Install:**

```bash
claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp
```

Any other MCP host: command `uvx`, args `--from papyrus-engine papyrus-mcp`.

**Tools:** `inspect_document`, `convert_document`, `convert_to_file`,
`convert_to_chunks`, `list_supported_formats`.

**awesome-mcp-servers line:**

```markdown
- [abhichat85/papyrus](https://github.com/abhichat85/papyrus) 🐍 🏠 - Read PDF, Word, PowerPoint, Excel, HTML, EPUB and email as clean Markdown with tables, headings and page anchors intact. Local, deterministic, no LLM.
```
