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

## Submissions

Ready-to-paste text for the LangChain and LlamaIndex integration lists. The
maintainers of Papyrus open these themselves; nothing here is submitted
automatically. Replace the install line with `pip install "papyrus-engine[langchain]"`
(or `[llamaindex]`) once `papyrus-engine` is on PyPI.

### LangChain

```text
Papyrus (document loader)

Papyrus Core is an open-source (Apache-2.0) engine that converts PDF, Word,
PowerPoint, Excel, HTML, EPUB, email, notebooks and ZIP archives into clean,
structured Markdown, with no LLM in the conversion path. PapyrusLoader turns
each heading-aware chunk into one LangChain Document, with its heading path,
page and sha256 checksum as flat metadata, so answers can cite where a fact
came from.

Install:
  pip install "papyrus-engine[langchain] @ git+https://github.com/abhichat85/papyrus"

Example:
  from papyrus.integrations.langchain import PapyrusLoader

  docs = PapyrusLoader("report.pdf").load()
  for doc in docs[:3]:
      print(doc.metadata["heading_path"], doc.metadata["page"])
      print(doc.page_content[:80])

Repository: https://github.com/abhichat85/papyrus
Guide: docs/guides/rag-langchain.md
```

### LlamaIndex

```text
Papyrus (reader)

Papyrus Core is an open-source (Apache-2.0) engine that converts PDF, Word,
PowerPoint, Excel, HTML, EPUB, email, notebooks and ZIP archives into clean,
structured Markdown, with no LLM in the conversion path. PapyrusReader turns
each heading-aware chunk into one LlamaIndex Document, with its heading path,
page and sha256 checksum as flat metadata, and works as a file extractor for
SimpleDirectoryReader.

Install:
  pip install "papyrus-engine[llamaindex] @ git+https://github.com/abhichat85/papyrus"

Example:
  from papyrus.integrations.llamaindex import PapyrusReader

  docs = PapyrusReader().load_data("report.pdf")
  for doc in docs[:3]:
      print(doc.metadata["heading_path"], doc.metadata["page"])
      print(doc.text[:80])

Repository: https://github.com/abhichat85/papyrus
Guide: docs/guides/rag-llamaindex.md
```

## Read next

- [RAG with LangChain](guides/rag-langchain.md) — load, index and cite with `PapyrusLoader`.
- [RAG with LlamaIndex](guides/rag-llamaindex.md) — read files with `PapyrusReader`.
- [Papyrus in Claude Code](guides/mcp-claude-code.md) — the MCP server and the skill.
