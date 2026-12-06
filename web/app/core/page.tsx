import type { Metadata } from "next";
import AgentInstall from "@/components/AgentInstall";
import CommandPanel, { type Step } from "@/components/CommandPanel";
import CopyButton from "@/components/CopyButton";
import GithubMark from "@/components/GithubMark";
import Frame from "@/components/Frame";
import HostingTable from "@/components/HostingTable";
import Ico from "@/components/Ico";
import ProductHero from "@/components/ProductHero";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";
import { INSTALL_SHORT, MCP_ADD, UVX } from "@/lib/install";
import { GITHUB, LICENSE_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Papyrus Core — the open-source document engine",
  description:
    "Papyrus Core turns PDF, Word, PowerPoint, Excel, HTML and more into clean Markdown on your own machine. CLI, Python, MCP server and Docker. Apache-2.0.",
};

const STEPS: Step[] = [
  {
    id: "cli",
    name: "Command line",
    line: "Convert one file, or a whole folder, from your terminal.",
    command: `${INSTALL_SHORT} && papyrus convert report.pdf`,
    shows: `$ ${INSTALL_SHORT}
$ papyrus convert report.pdf

---
title: Annual Report 2025
source: {filename: report.pdf, format: pdf}
---

# Annual Report 2025

## Executive Summary

Revenue grew 41% year over year…

| Metric  |   2024 |   2025 |
| ------- | -----: | -----: |
| Revenue | $10.0M | $14.1M |`,
  },
  {
    id: "python",
    name: "Python",
    line: "Call it from your own code, and get the structure back too.",
    command: `from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True))
print(result.markdown)`,
    shows: `from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True))

result.markdown          # the Markdown, as a string
result.document.blocks   # headings, tables, lists, code
result.chunks            # pieces with their heading and page
result.write("out/")     # .md, chunks.jsonl and assets/`,
  },
  {
    id: "mcp",
    name: "MCP server",
    line: "Let Claude, Cursor or any MCP host read your documents.",
    command: MCP_ADD,
    shows: `$ ${MCP_ADD}

Five tools for your agent:
  inspect_document      what is this file, and how big?
  convert_document      read it as Markdown
  convert_to_file       write Markdown next to it
  convert_to_chunks     pieces for a retrieval index
  list_supported_formats

Long documents come back in pages, with the next call
printed at the end, so a 300-page report never fills
the context window.`,
  },
  {
    id: "docker",
    name: "Docker",
    line: "Run the HTTP API next to the files it reads.",
    command: "docker compose up",
    shows: `$ git clone ${GITHUB}
$ cd papyrus && docker compose up

engine  → http://localhost:8787   (HTTP API, /docs)
web     → http://localhost:3473   (this site, locally)

$ curl -F file=@report.pdf http://localhost:8787/v1/convert`,
  },
];

export default function CorePage() {
  return (
    <>
      <SiteNav current="core" />
      <main>
        <ProductHero
          product="Papyrus Core"
          title={
            <>
              The whole engine.
              <span className="answer">Yours to run.</span>
            </>
          }
          lede="Papyrus Core is the open-source engine behind this site. Install it and every file stays on your machine: no upload, no account, and limits you set yourself."
          action={
            <>
              <div className="install" id="install">
                <code>
                  {INSTALL_SHORT.split("/").map((part, i, all) => (
                    <span key={i}>
                      {part}
                      {i < all.length - 1 ? (
                        <>
                          /<wbr />
                        </>
                      ) : null}
                    </span>
                  ))}
                </code>
                <CopyButton text={INSTALL_SHORT} label="Copy" icon className="btn" />
              </div>
              <div className="phero-row">
                <a className="btn btn--ghost" href="#agent">
                  <Ico name="agents" />
                  Install in your coding agent
                </a>
                <a className="text-link" href={GITHUB}>
                  Source on GitHub
                </a>
              </div>
            </>
          }
          floors={[
            { label: "your file", note: "PDF, Word, slides, sheets and more", face: "bytes" },
            { label: "detect", note: "by what the file is, not its name", face: "lines" },
            { label: "Document IR", note: "headings, tables, lists, pages", face: "grooves", wood: true },
            { label: "render", note: "Markdown, chunks, JSON", face: "markdown" },
          ]}
          caption="papyrus convert report.pdf · on your machine"
          surfaces={[
            { label: "CLI", href: "#cli", icon: "cli" },
            { label: "Python", href: "#python", icon: "python" },
            { label: "MCP", href: "#mcp", icon: "mcp" },
            { label: "Docker", href: "#docker", icon: "docker" },
          ]}
        />

        <Frame
          id="agent"
          rail="In your agent"
          icon="mcp"
          title="Install in your coding agent."
          lede="One click for Cursor, VS Code and LM Studio. A line to copy for Claude Code, and a config block for Claude Desktop and every other MCP host."
        >
          <AgentInstall title={false} />
        </Frame>

        <Frame
          id="surfaces"
          rail="Four ways in"
          icon="cli"
          title="Start with one command."
          lede="The same engine behind every one of them, so the same file gives the same Markdown whichever way you call it."
        >
          <CommandPanel steps={STEPS} label="Ways to run Papyrus Core" />
        </Frame>

        <Frame
          id="hosting"
          rail="Run it or let us"
          icon="hosting"
          title="Your machine, or ours."
          lede="Core is the engine. Cloud and Dev are the same engine, run by us, for when you'd rather not run it yourself."
        >
          <HostingTable current="core" />
        </Frame>

        <Frame
          rail="Open source"
          icon="license"
          tone="sunk"
          title="Read it, change it, ship it."
          lede={
            <>
              Papyrus Core is <a href={LICENSE_URL}>Apache-2.0</a>. Its PDF support comes from PyMuPDF,
              which is AGPL-3.0: if you run Papyrus as part of a network service you ship, those terms
              apply to that service unless you hold an Artifex license. Running it yourself, or in
              open-source work, is unaffected.
            </>
          }
        >
          <div className="close-actions">
            <a className="btn" href={GITHUB}>
              <GithubMark />
              Get the source
            </a>
            <CopyButton text={`${UVX} papyrus convert report.pdf`} label="Copy a no-install try" icon className="btn btn--ghost" />
          </div>
        </Frame>
      </main>
      <SiteFooter />
    </>
  );
}
