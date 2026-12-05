/**
 * Install lines, from one switch. `pip install papyrus-engine` only works
 * once the package is on PyPI; until then every install line on the site
 * shows the command that works today, straight from GitHub.
 */
export const PYPI_LIVE = false;

const SOURCE = "git+https://github.com/abhichat85/papyrus";

export const INSTALL = PYPI_LIVE ? "pip install papyrus-engine" : `pip install "papyrus-engine @ ${SOURCE}"`;
/** Papyrus Core with the OCR extra, for scanned pages and images (Tesseract installed separately). */
export const INSTALL_OCR = PYPI_LIVE ? 'pip install "papyrus-engine[ocr]"' : `pip install "papyrus-engine[ocr] @ ${SOURCE}"`;
/** Papyrus Core with the HTTP server (`papyrus serve`). */
export const INSTALL_API = PYPI_LIVE ? 'pip install "papyrus-engine[api]"' : `pip install "papyrus-engine[api] @ ${SOURCE}"`;
export const INSTALL_SHORT = PYPI_LIVE ? "pip install papyrus-engine" : `pip install ${SOURCE}`;
export const UVX = PYPI_LIVE ? "uvx --from papyrus-engine" : `uvx --from ${SOURCE}`;
export const MCP_ADD = `claude mcp add papyrus -- ${UVX} papyrus-mcp`;

/** What "Set up with your coding agent" copies: a prompt any coding agent can follow. */
export const AGENT_PROMPT = `Set up Papyrus for me so you can read PDFs, Word, PowerPoint, Excel, HTML and other documents as clean Markdown.

1. Add the Papyrus MCP server: ${MCP_ADD}
   (in other MCP hosts, add a server that runs: ${UVX} papyrus-mcp)
2. Confirm it works by calling list_supported_formats.
3. From now on, when I point you at a document: call inspect_document first to see its size, then convert_document to read it, or convert_to_chunks if we're building a retrieval index. Long documents paginate; follow the next call printed in the footer.

Papyrus runs locally, makes no LLM calls, and never uploads the file.`;
