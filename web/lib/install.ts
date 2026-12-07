/**
 * Install lines, from one switch. `PYPI_LIVE` is true: `papyrus-engine` is
 * on PyPI, so every install line on the site is the PyPI form. The GitHub
 * source lines below are the fallback if the switch is ever turned off.
 *
 * Do not deploy this file before PyPI serves 1.0.0: until then the PyPI
 * lines would 404 for anyone who copies them.
 */
export const PYPI_LIVE = true;

const SOURCE = "git+https://github.com/abhichat85/papyrus";

export const INSTALL = PYPI_LIVE ? "pip install papyrus-engine" : `pip install "papyrus-engine @ ${SOURCE}"`;
/** Papyrus Core with the OCR extra, for scanned pages and images (Tesseract installed separately). */
export const INSTALL_OCR = PYPI_LIVE ? 'pip install "papyrus-engine[ocr]"' : `pip install "papyrus-engine[ocr] @ ${SOURCE}"`;
/** Papyrus Core with the HTTP server (`papyrus serve`). */
export const INSTALL_API = PYPI_LIVE ? 'pip install "papyrus-engine[api]"' : `pip install "papyrus-engine[api] @ ${SOURCE}"`;
export const INSTALL_SHORT = PYPI_LIVE ? "pip install papyrus-engine" : `pip install ${SOURCE}`;
export const UVX = PYPI_LIVE ? "uvx --from papyrus-engine" : `uvx --from ${SOURCE}`;

/* ── the MCP server, for every host ─────────────────────────────── */

/** The name every host files the server under. */
export const MCP_NAME = "papyrus";

/** One MCP server entry, as hosts store it: the command and its arguments. */
export type McpServer = { command: "uvx"; args: string[] };

/**
 * The `uvx` package spec for the MCP server. `ocr` adds the OCR extra, for
 * scanned pages and images; it needs Tesseract installed on the machine.
 */
export function mcpPackage(pypiLive: boolean, ocr = false): string {
  const pkg = ocr ? "papyrus-engine[ocr]" : "papyrus-engine";
  if (pypiLive) return pkg;
  // Without an extra, the bare git URL is the spec (it is what `UVX` shows).
  return ocr ? `${pkg} @ ${SOURCE}` : SOURCE;
}

/** The server entry a host runs: `uvx --from <package> papyrus-mcp`. */
export function mcpServer(pypiLive: boolean, ocr = false): McpServer {
  return { command: "uvx", args: ["--from", mcpPackage(pypiLive, ocr), "papyrus-mcp"] };
}

export const MCP_SERVER = mcpServer(PYPI_LIVE);
export const MCP_SERVER_OCR = mcpServer(PYPI_LIVE, true);

/** Quotes an argument for a POSIX shell only when it needs it (spaces, brackets). */
function shellArg(arg: string): string {
  return /^[\w@%+=:,./-]+$/.test(arg) ? arg : `"${arg}"`;
}

/** The Claude Code line: `claude mcp add papyrus -- uvx …`. */
export function mcpAddLine(server: McpServer): string {
  return `claude mcp add ${MCP_NAME} -- ${[server.command, ...server.args].map(shellArg).join(" ")}`;
}

export const MCP_ADD = mcpAddLine(MCP_SERVER);
export const MCP_ADD_OCR = mcpAddLine(MCP_SERVER_OCR);

/** The block Claude Desktop (and most other hosts) keep in their config file. */
export function mcpConfigJson(server: McpServer): string {
  return JSON.stringify({ mcpServers: { [MCP_NAME]: server } }, null, 2);
}

/* ── one-click install links ──────────────────────────────────────
   Every link is the https form, so it works from a browser and from a
   GitHub README. Formats, checked against each host's own docs:
   - Cursor: cursor://anysphere.cursor-deeplink/mcp/install?name=&config=
     (base64 of the server entry); https://cursor.com/install-mcp takes the
     same query and launches it.
   - VS Code: vscode:mcp/install?<url-encoded JSON with name> (Insiders:
     vscode-insiders:), wrapped in https://vscode.dev/redirect?url=.
   - LM Studio: lmstudio://add_mcp?name=&config= (base64 of the server
     entry); https://lmstudio.ai/install-mcp takes the same query.
   Windsurf has no documented install link, so it is not here. */

/** base64 of the entry's JSON. Hosts read it back with atob/JSON.parse; the JSON is ASCII. */
function base64Json(value: unknown): string {
  return btoa(JSON.stringify(value));
}

/** "Add to Cursor": opens Cursor, which asks before it adds the server. */
export function cursorInstallUrl(server: McpServer, name = MCP_NAME): string {
  return `https://cursor.com/install-mcp?name=${encodeURIComponent(name)}&config=${encodeURIComponent(base64Json(server))}`;
}

/** The VS Code link itself, `vscode:mcp/install?…`, before it is wrapped for the web. */
export function vscodeDeepLink(server: McpServer, { insiders = false, name = MCP_NAME } = {}): string {
  const scheme = insiders ? "vscode-insiders" : "vscode";
  return `${scheme}:mcp/install?${encodeURIComponent(JSON.stringify({ name, ...server }))}`;
}

/** "Install in VS Code": opens the server's details in VS Code to review before installing. */
export function vscodeInstallUrl(server: McpServer, options: { insiders?: boolean; name?: string } = {}): string {
  return `https://vscode.dev/redirect?url=${encodeURIComponent(vscodeDeepLink(server, options))}`;
}

/** "Add to LM Studio": opens LM Studio, which asks before it adds the server. */
export function lmStudioInstallUrl(server: McpServer, name = MCP_NAME): string {
  return `https://lmstudio.ai/install-mcp?name=${encodeURIComponent(name)}&config=${encodeURIComponent(base64Json(server))}`;
}

export type InstallHost = { id: string; name: string; href: (server: McpServer) => string };

/** The hosts with a one-click install, in the order the site lists them. */
export const INSTALL_HOSTS: InstallHost[] = [
  { id: "cursor", name: "Cursor", href: (server) => cursorInstallUrl(server) },
  { id: "vscode", name: "VS Code", href: (server) => vscodeInstallUrl(server) },
  { id: "vscode-insiders", name: "VS Code Insiders", href: (server) => vscodeInstallUrl(server, { insiders: true }) },
  { id: "lmstudio", name: "LM Studio", href: (server) => lmStudioInstallUrl(server) },
];

/** What "Copy prompt" copies: a prompt any coding agent can follow to set Papyrus up. */
export const AGENT_PROMPT = `Set up Papyrus for me so you can read PDFs, Word, PowerPoint, Excel, HTML and other documents as clean Markdown.

1. Add the Papyrus MCP server: ${MCP_ADD}
   (in other MCP hosts, add a server that runs: ${UVX} papyrus-mcp)
2. Confirm it works by calling list_supported_formats.
3. From now on, when I point you at a document: call inspect_document first to see its size, then convert_document to read it, or convert_to_chunks if we're building a retrieval index. Long documents paginate; follow the next call printed in the footer.

Papyrus runs locally, makes no LLM calls, and never uploads the file.`;
