"use client";

import { useId, useRef, useState } from "react";
import Ico, { type IconName } from "@/components/Ico";
import {
  AGENT_PROMPT,
  INSTALL_HOSTS,
  MCP_ADD,
  MCP_ADD_OCR,
  MCP_SERVER,
  MCP_SERVER_OCR,
  mcpConfigJson,
} from "@/lib/install";

type Row = {
  id: string;
  name: string;
  icon: IconName;
  /** What the row shows; the prompt row shows a line about it instead. */
  shows?: string;
  note?: string;
  copy: string;
  /** The copy button's label, and what it copies for screen readers. */
  button: string;
  copies: string;
  /** Read out once copied. */
  said: string;
  block?: boolean;
};

/**
 * Papyrus Core's MCP server, into whichever agent you use: a one-click
 * link for each host that has one, and something to copy for the rest.
 * The OCR switch changes every link and line together.
 */
export default function AgentInstall({ title = true }: { title?: boolean }) {
  const [ocr, setOcr] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [said, setSaid] = useState("");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const uid = useId();

  const server = ocr ? MCP_SERVER_OCR : MCP_SERVER;
  const rows: Row[] = [
    {
      id: "claude-code",
      name: "Claude Code",
      icon: "cli",
      shows: ocr ? MCP_ADD_OCR : MCP_ADD,
      copy: ocr ? MCP_ADD_OCR : MCP_ADD,
      button: "Copy",
      copies: "the Claude Code command",
      said: "Claude Code command copied",
    },
    {
      id: "config",
      name: "Claude Desktop and other hosts",
      icon: "json",
      shows: mcpConfigJson(server),
      copy: mcpConfigJson(server),
      button: "Copy",
      copies: "the config block",
      said: "Config block copied",
      block: true,
    },
    {
      id: "prompt",
      name: "Any coding agent",
      icon: "agents",
      note: "A prompt that has your agent add Papyrus, check it works, and learn when to use each tool.",
      copy: AGENT_PROMPT,
      button: "Copy prompt",
      copies: "for your coding agent",
      said: "Prompt copied. Paste it to your agent.",
    },
  ];

  async function copy(row: Row) {
    try {
      await navigator.clipboard.writeText(row.copy);
      setCopied(row.id);
      setSaid(row.said);
      clearTimeout(timer.current);
      timer.current = setTimeout(() => {
        setCopied(null);
        setSaid("");
      }, 2000);
    } catch {
      setCopied(null);
      setSaid("Could not copy. Select the text and copy it yourself.");
    }
  }

  return (
    <div className="agent-install" role="group" aria-labelledby={title ? `${uid}-title` : undefined} aria-label={title ? undefined : "Install in your coding agent"}>
      {title ? (
        <h3 className="agent-install-title" id={`${uid}-title`}>
          <Ico name="mcp" />
          Install in your coding agent
        </h3>
      ) : null}

      <div className="agent-hosts">
        <p className="agent-hosts-label">One click:</p>
        <ul className="agent-hosts-list">
          {INSTALL_HOSTS.map((host) => (
            <li key={host.id}>
              <a className="btn btn--ghost btn--small" href={host.href(server)}>
                <Ico name="install" />
                <span className="sr-only">Install in </span>
                {host.name}
              </a>
            </li>
          ))}
        </ul>
      </div>
      <p className="agent-install-fine">
        Each opens the app and asks before it adds the server. It runs <code>uvx</code> on your machine: no LLM, no
        upload.
      </p>

      <label className="tool-check agent-ocr">
        <input type="checkbox" checked={ocr} onChange={(event) => setOcr(event.target.checked)} />
        Read scanned pages and images too (OCR; install Tesseract first)
      </label>

      <ul className="agent-rows">
        {rows.map((row) => (
          <li className="agent-row" key={row.id}>
            <span className="agent-row-name" id={`${uid}-${row.id}`}>
              <Ico name={row.icon} />
              {row.name}
            </span>
            {row.block ? (
              <pre className="agent-row-code agent-row-code--block" tabIndex={0} aria-labelledby={`${uid}-${row.id}`}>
                <code>{row.shows}</code>
              </pre>
            ) : row.shows ? (
              <code className="agent-row-code">{row.shows}</code>
            ) : (
              <p className="agent-row-note">{row.note}</p>
            )}
            <button
              type="button"
              className="btn btn--ghost btn--small agent-row-copy"
              onClick={() => copy(row)}
            >
              <Ico name={copied === row.id ? "check" : "copy"} />
              {copied === row.id ? "Copied" : row.button}
              <span className="sr-only"> {row.copies}</span>
            </button>
          </li>
        ))}
      </ul>
      <p className="sr-only" role="status" aria-live="polite">
        {said}
      </p>
    </div>
  );
}
