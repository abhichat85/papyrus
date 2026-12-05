# Examples

Short and runnable. CI runs every one of them (`tests/test_examples.py`, plus
`http_api.ts` against a live `papyrus serve`), so they do not rot.

| Example | What it shows | Run |
| --- | --- | --- |
| `folder_to_package.py` | Convert a whole folder into Papyrus packages with `Converter` | `python examples/folder_to_package.py IN_DIR OUT_DIR` |
| `rag_index.py` | A pure-Python BM25 index over chunks, with heading and page citations | `python examples/rag_index.py OUT_DIR/report.chunks.jsonl "revenue"` |
| `http_api.ts` | Call `papyrus serve` from Node 22 with `fetch` | `node --experimental-strip-types examples/http_api.ts report.pdf` |
| `mcp_claude_code.md` | Add Papyrus to Claude Code over MCP | see the file |
| `mcp_check.py` | Prove the MCP server offers exactly the five tools | `python examples/mcp_check.py` |

`folder_to_package.py` names outputs exactly as `papyrus convert DIR -o OUT` does:
files in sorted order, non-recursive; the first `report.*` becomes `report.md`, a
later one with the same stem becomes `report-pdf.md`, then `report-2.md`.

Install first: `pip install "papyrus-engine[api,mcp]"` (from source until it is on
PyPI: `pip install ".[api,mcp]"`). For the HTTP example, start the server with
`papyrus serve --port 8787` and set `PAPYRUS_API` if it is elsewhere.
