import { GITHUB } from "@/lib/site";

// Same base as sitemap.ts; set SITE_URL once a custom domain is live.
const BASE = (process.env.SITE_URL ?? "https://papyrus-web.vercel.app").replace(/\/$/, "");

// Docs live on GitHub until docs.<domain> exists.
const DOCS = `${GITHUB}/blob/main/docs`;

const BODY = `# Papyrus

> Papyrus turns PDF, Word, PowerPoint, Excel, HTML and more into clean, structured Markdown for agents, indexes and evals. No LLM in the path. Papyrus Core is open source (Apache-2.0); Papyrus Cloud converts in the browser and uploads are never stored.

## Products

- [Home](${BASE}/): the converter, and what Papyrus does
- [Papyrus Core](${BASE}/core): the open-source engine: CLI, Python library, MCP server, Docker
- [Papyrus Cloud](${BASE}/cloud): the browser converter, the link trick and free tools
- [Papyrus Dev](${BASE}/dev): the engine as a hosted API (beta)
- [Pricing](${BASE}/pricing): what is free and what is planned
- [Convert a file](${BASE}/convert): upload a file, get Markdown

## Trust

- [Benchmark](${BASE}/benchmark): how Papyrus's output compares, and how it is measured
- [Changelog](${BASE}/changelog): what changed in each release
- [Privacy](${BASE}/privacy): what is and is not collected or stored
- [Security](${BASE}/security): how files are handled and how to report a problem

## Docs

- [Document IR](${DOCS}/IR.md): the intermediate representation every parser emits and every renderer reads
- [Errors](${DOCS}/errors.md): every error code, what causes it, how to fix it
- [Source and README](${GITHUB}): install, CLI and MCP server

## Optional

- [Terms](${BASE}/terms): terms of use
- [Sitemap](${BASE}/sitemap.xml)
`;

export const dynamic = "force-static";

export function GET() {
  return new Response(BODY, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
