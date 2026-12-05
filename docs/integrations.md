# Integrations

Papyrus Core plugs into the tools you already use. Nothing here is imported by
`import papyrus`; each integration is an extra that imports its framework
only when you ask for it.

| Integration | Install | Guide |
| --- | --- | --- |
| LangChain loader (`PapyrusLoader`) | `pip install "papyrus-engine[langchain] @ git+https://github.com/abhichat85/papyrus"` | [RAG with LangChain](guides/rag-langchain.md) |
| LlamaIndex reader (`PapyrusReader`) | `pip install "papyrus-engine[llamaindex] @ git+https://github.com/abhichat85/papyrus"` | [RAG with LlamaIndex](guides/rag-llamaindex.md) |
| MCP server (Claude Code, Claude Desktop, Cursor, VS Code) | `uvx`, see [MCP](mcp.md) | [Claude Code guide](guides/mcp-claude-code.md) |
| Claude Code skill | copy a folder | [Claude Code guide](guides/mcp-claude-code.md) |
| GitHub Actions and other CI | the CLI | [Papyrus in CI](guides/ci.md) |
| Anything else | the [HTTP API](http-api.md) | |

PyPI is not live yet, so the lines above install from source. Once
`papyrus-engine` is published, they become `pip install "papyrus-engine[langchain]"`
and `pip install "papyrus-engine[llamaindex]"`.

## Metadata

The LangChain and LlamaIndex wrappers produce the same metadata, flat so every
vector store accepts it:

| Key | Meaning |
| --- | --- |
| `source` | the path you passed |
| `format` | the detected format, such as `pdf` or `docx` |
| `sha256` | hash of the source file |
| `chunk_index` | position of the chunk (`mode="chunks"`) |
| `heading_path` | the chunk's headings joined with ` > ` (`mode="chunks"`) |
| `page` | the first page the chunk comes from, or `None` (`mode="chunks"`) |
| `title` | the document's title (`mode="document"`) |

`mode="chunks"` (the default) gives one document per heading-aware chunk;
`mode="document"` gives one document holding the whole Markdown. A file
Papyrus cannot read raises a `PapyrusError`; it never returns an empty list
silently.
