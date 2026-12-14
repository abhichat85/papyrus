import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  AGENT_PROMPT,
  INSTALL,
  INSTALL_API,
  INSTALL_HOSTS,
  INSTALL_OCR,
  INSTALL_SHORT,
  MCP_ADD,
  MCP_ADD_OCR,
  MCP_SERVER,
  MCP_SERVER_OCR,
  PYPI_LIVE,
  UVX,
  cursorInstallUrl,
  lmStudioInstallUrl,
  mcpAddLine,
  mcpConfigJson,
  mcpServer,
  vscodeDeepLink,
  vscodeInstallUrl,
} from "./install";

const GIT = "git+https://github.com/abhichat85/papyrus";

/** The JSON a Cursor or LM Studio link carries, read back the way the host reads it. */
function base64Config(href: string, origin: string, path: string) {
  const url = new URL(href);
  expect(url.origin).toBe(origin);
  expect(url.pathname).toBe(path);
  expect(url.searchParams.get("name")).toBe("papyrus");
  return JSON.parse(atob(url.searchParams.get("config")!));
}

/** The JSON a VS Code link carries, unwrapped from the vscode.dev redirect. */
function vscodeConfig(href: string, scheme: string) {
  const url = new URL(href);
  expect(url.origin).toBe("https://vscode.dev");
  expect(url.pathname).toBe("/redirect");
  const inner = url.searchParams.get("url")!;
  const prefix = `${scheme}:mcp/install?`;
  expect(inner.startsWith(prefix)).toBe(true);
  return JSON.parse(decodeURIComponent(inner.slice(prefix.length)));
}

describe("the MCP server entry follows the PyPI switch", () => {
  it("runs from GitHub until the package is on PyPI", () => {
    expect(mcpServer(false)).toEqual({ command: "uvx", args: ["--from", GIT, "papyrus-mcp"] });
    expect(mcpServer(false, true)).toEqual({
      command: "uvx",
      args: ["--from", `papyrus-engine[ocr] @ ${GIT}`, "papyrus-mcp"],
    });
  });

  it("runs from PyPI once it is live", () => {
    expect(mcpServer(true)).toEqual({ command: "uvx", args: ["--from", "papyrus-engine", "papyrus-mcp"] });
    expect(mcpServer(true, true)).toEqual({ command: "uvx", args: ["--from", "papyrus-engine[ocr]", "papyrus-mcp"] });
  });

  it("is the entry the site ships for today's switch", () => {
    expect(MCP_SERVER).toEqual(mcpServer(PYPI_LIVE));
    expect(MCP_SERVER_OCR).toEqual(mcpServer(PYPI_LIVE, true));
  });
});

describe("the Claude Code line", () => {
  it("is the same command the site has always shown", () => {
    expect(MCP_ADD).toBe(`claude mcp add papyrus -- ${UVX} papyrus-mcp`);
  });

  it("quotes the OCR spec for the shell, as the README does", () => {
    expect(mcpAddLine(mcpServer(false, true))).toBe(
      `claude mcp add papyrus -- uvx --from "papyrus-engine[ocr] @ ${GIT}" papyrus-mcp`,
    );
    expect(mcpAddLine(mcpServer(true, true))).toBe('claude mcp add papyrus -- uvx --from "papyrus-engine[ocr]" papyrus-mcp');
    expect(mcpAddLine(mcpServer(true))).toBe("claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp");
    expect(MCP_ADD_OCR).toBe(mcpAddLine(MCP_SERVER_OCR));
  });
});

describe("the config block for Claude Desktop and other hosts", () => {
  for (const live of [false, true]) {
    it(`parses back to one papyrus server (PyPI live: ${live})`, () => {
      const server = mcpServer(live);
      expect(JSON.parse(mcpConfigJson(server))).toEqual({ mcpServers: { papyrus: server } });
    });
  }
});

describe("one-click install links round-trip the server entry", () => {
  for (const live of [false, true]) {
    for (const ocr of [false, true]) {
      const server = mcpServer(live, ocr);
      const label = `PyPI live: ${live}, OCR: ${ocr}`;

      it(`Cursor (${label})`, () => {
        expect(base64Config(cursorInstallUrl(server), "https://cursor.com", "/install-mcp")).toEqual(server);
      });

      it(`LM Studio (${label})`, () => {
        expect(base64Config(lmStudioInstallUrl(server), "https://lmstudio.ai", "/install-mcp")).toEqual(server);
      });

      it(`VS Code and VS Code Insiders (${label})`, () => {
        expect(vscodeConfig(vscodeInstallUrl(server), "vscode")).toEqual({ name: "papyrus", ...server });
        expect(vscodeConfig(vscodeInstallUrl(server, { insiders: true }), "vscode-insiders")).toEqual({
          name: "papyrus",
          ...server,
        });
      });
    }
  }

  it("carries the right package spec for each switch state", () => {
    const spec = (href: string) => base64Config(href, "https://cursor.com", "/install-mcp").args[1];
    expect(spec(cursorInstallUrl(mcpServer(false)))).toBe(GIT);
    expect(spec(cursorInstallUrl(mcpServer(true)))).toBe("papyrus-engine");
    expect(spec(cursorInstallUrl(mcpServer(true, true)))).toBe("papyrus-engine[ocr]");
  });

  it("encodes the config so it survives a query string", () => {
    // base64 can carry + / =, which a query string would otherwise mangle.
    for (const href of [cursorInstallUrl(MCP_SERVER_OCR), lmStudioInstallUrl(MCP_SERVER_OCR)]) {
      const raw = href.split("config=")[1];
      expect(raw).not.toMatch(/[+/=]/);
    }
    // The vscode.dev redirect decodes its url once; the JSON inside must still be encoded.
    const inner = new URL(vscodeInstallUrl(MCP_SERVER_OCR)).searchParams.get("url")!;
    expect(inner).toBe(vscodeDeepLink(MCP_SERVER_OCR));
    expect(inner).not.toMatch(/[{}" ]/);
  });

  it("lists each verified host once, every link https", () => {
    expect(INSTALL_HOSTS.map((h) => h.name)).toEqual(["Cursor", "VS Code", "VS Code Insiders", "LM Studio"]);
    for (const host of INSTALL_HOSTS) {
      expect(new URL(host.href(MCP_SERVER)).protocol).toBe("https:");
    }
  });
});

describe("the README's install badges", () => {
  const readme = readFileSync(new URL("../../README.md", import.meta.url), "utf8");

  it("link to the same installs the site builds, so they flip with the PyPI switch", () => {
    expect(readme).toContain(`(${cursorInstallUrl(MCP_SERVER)})`);
    expect(readme).toContain(`(${vscodeInstallUrl(MCP_SERVER)})`);
  });
});

describe("install lines", () => {
  it("are the PyPI form, since 1.0.0 is published", () => {
    expect(PYPI_LIVE).toBe(true);
    expect(INSTALL).toBe("pip install papyrus-engine");
    expect(INSTALL_SHORT).toBe("pip install papyrus-engine");
    expect(INSTALL_OCR).toBe('pip install "papyrus-engine[ocr]"');
    expect(INSTALL_API).toBe('pip install "papyrus-engine[api]"');
    expect(UVX).toBe("uvx --from papyrus-engine");
    expect(MCP_ADD).toBe("claude mcp add papyrus -- uvx --from papyrus-engine papyrus-mcp");
  });

  it("never show a git install as the primary line", () => {
    for (const line of [INSTALL, INSTALL_SHORT, INSTALL_OCR, INSTALL_API, UVX, MCP_ADD, AGENT_PROMPT]) {
      expect(line).not.toContain("git+");
    }
  });
});
