# Choose your interface

Papyrus is one engine with several ways in: pick the one that fits where your
documents are and who reads the result.

Every interface below runs the same conversion. What changes is how you call
it, where it runs and which limits apply.

## At a glance

| Interface | Use it when | Where it runs |
| --- | --- | --- |
| [Command line](cli.md) | You convert files by hand, in a script or in CI. | Your machine |
| [Python library](python.md) | Your pipeline or RAG loader is written in Python. | Inside your process |
| [MCP server](mcp.md) | An agent (Claude Code, Claude Desktop, Cursor, VS Code) should read files. | Your machine, started by the agent host |
| [HTTP server](http-api.md) | Your code is in another language, or several apps share one service. | Your machine or your server |
| [Docker](docker.md) | You want the HTTP server, and the web converter, in containers. | Your host |
| [Papyrus Cloud](cloud.md) | You have a file or two and want nothing to install. | Hosted |
| [Papyrus Dev](dev.md) | You convert many files from code and want nothing to run. | Hosted, private beta |

The first five are Papyrus Core, the open-source engine; your files stay on
the machine that runs it.

## Command line

`papyrus convert report.pdf` prints the Markdown; `-o out/` writes a package
with chunks, the IR and images. It converts whole folders, and the exit code
tells a CI job whether anything converted. Start with the
[Quickstart](quickstart.md); every flag is in the [CLI reference](cli.md).

## Python library

`from papyrus import convert` gives you the Markdown, the
[Document IR](IR.md), the chunks and the warnings as Python objects, with no
server and no subprocess. The LangChain loader and LlamaIndex reader are built
on it. See [Python](python.md) and [Integrations](integrations.md).

## MCP server

`papyrus-mcp` gives an agent five tools: inspect a file, read it as Markdown in
slices, write it to disk, chunk it, and list the formats. The agent host starts
it over stdio, so there is nothing to keep running. See [MCP](mcp.md) and the
[Claude Code guide](guides/mcp-claude-code.md).

## HTTP server

`papyrus serve` (with the `[api]` extra) answers `POST /v1/convert` and the
other endpoints from any language. It converts in memory and writes nothing
to disk. Set an API key and a rate limit before you expose it. See the
[HTTP API](http-api.md) and [Configuration](configuration.md).

## Docker

The same HTTP server as an image that runs as a non-root user, plus a compose
file that adds the web converter. See [Docker](docker.md).

## Papyrus Cloud

The website: drop a file in the browser, or put the Cloud address in front of
a public document link. Nothing to install; it suits a quick look, not a
pipeline. See [Papyrus Cloud](cloud.md).

## Papyrus Dev

The HTTP API, hosted, with keys and a monthly allowance of pages. Code written
against a local `papyrus serve` carries over with a new address and a key. It
is in private beta. See [Papyrus Dev](dev.md).

## What stays the same

- **One engine.** Every interface calls the same converter, so the same file
  gives the same Markdown, whichever way it went in.
- **One structure.** Every parser produces the [Document IR](IR.md), and the
  Markdown, the chunks and the JSON are all rendered from it.
- **One output package.** The CLI's `-o` folder and the HTTP server's bundle
  name their Markdown, chunks, IR and images by the same rules. See
  [Output package](output.md).
- **One error shape.** The HTTP server and Papyrus Dev answer every error
  with the same JSON and the same [codes](errors.md); in Python every failure
  is a `PapyrusError`.

> **Note:** Defaults differ where the reader differs. The MCP tools leave out
> the YAML provenance header and replace images with placeholders, because the
> Markdown goes into an agent's context. Pass the same options and you get the
> same Markdown.

## What differs: limits and OCR

| Product | Largest file | Pages | OCR for scans and images | Key |
| --- | --- | --- | --- | --- |
| Papyrus Core | 50 MB by default, configurable | 2,000 pages of a PDF by default, configurable | Yes, with the `[ocr]` extra and Tesseract | None, unless you set one |
| Papyrus Cloud | 4 MB | the first 40 pages of a PDF | No | None |
| Papyrus Dev | 10 MB | 50 pages per document, 1,000 pages a month on the Free plan | No | An API key |

Papyrus Dev's limits are in [Limits](dev/limits.md), and Papyrus Core's are in
[Configuration](configuration.md).

## Read next

- [Quickstart](quickstart.md) — convert your first document with the command line.
- [Installation](installation.md) — requirements, extras and Docker.
- [Configuration](configuration.md) — every environment variable, with its default.
