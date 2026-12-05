import { describe, expect, it } from "vitest";
import { AGENT_PROMPT, INSTALL, INSTALL_API, INSTALL_OCR, INSTALL_SHORT, MCP_ADD, PYPI_LIVE, UVX } from "./install";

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
