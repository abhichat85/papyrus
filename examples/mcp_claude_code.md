# Papyrus in Claude Code (MCP)

Give Claude Code a way to read PDFs, Word, PowerPoint, Excel, HTML and other
documents as clean Markdown, deterministically and with no LLM in the loop.

## Set up

```sh
claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp
```

Until `papyrus-engine` is published to PyPI, that line will not resolve. Install
from source instead:

```sh
claude mcp add papyrus -- uvx --from git+https://github.com/abhichat85/papyrus papyrus-mcp
```

To keep the server inside one project, add `--env PAPYRUS_MCP_ROOT="$PWD"`
before the server name: every read and write must then resolve inside
that directory. Without it the server can read any file you can. Existing
output files are only replaced when a call passes `overwrite=true`. See
[docs/mcp.md](../docs/mcp.md#what-the-server-can-touch).

## The five tools

| Tool | Use it to |
| --- | --- |
| `inspect_document` | See what a file is and how big it is, cheaply, before reading it. |
| `convert_document` | Read a file as Markdown (with offset and length for long ones). |
| `convert_to_file` | Write the Markdown package to disk, for large files or batches. |
| `convert_to_chunks` | Get heading-aware chunks with page numbers, for a retrieval index. |
| `list_supported_formats` | List what Papyrus reads, by format family and status, and what it refuses. |

## Check it

`mcp_check.py` starts the server over stdio and asserts exactly these five
tools. CI runs it on every change.

```sh
pip install "papyrus-engine @ git+https://github.com/abhichat85/papyrus"
python examples/mcp_check.py
# once published on PyPI: pip install papyrus-engine
```

Then, in Claude Code, ask: "Use papyrus to read ./report.pdf and summarise it."
