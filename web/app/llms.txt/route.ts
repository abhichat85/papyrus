import { docsSection, formatsSection } from "@/lib/llms";
import { DOCS_SITE_URL, SITE_URL as BASE } from "@/lib/site";

const BODY = `# Papyrus

> Papyrus turns PDF, Word, PowerPoint, Excel, HTML and more into clean, structured Markdown for agents, indexes and evals. No LLM in the path. Papyrus Core is open source (Apache-2.0); Papyrus Cloud converts on the server, in memory, and uploads are never stored; only the downloads are built in your browser.

## Products

- [Home](${BASE}/): the converter, and what Papyrus does
- [Papyrus Core](${BASE}/core): the open-source engine: CLI, Python library, MCP server, Docker
- [Papyrus Cloud](${BASE}/cloud): the browser converter, the link trick and free tools
- [Papyrus Dev](${BASE}/dev): the engine as a hosted API (private beta, request access)
- [Pricing](${BASE}/pricing): what is free and what is planned
- [Convert a file](${BASE}/convert): upload a file, get Markdown

${formatsSection(BASE)}
## Trust

- [Benchmark](${BASE}/benchmark): how Papyrus's output compares, and how it is measured
- [Changelog](${BASE}/changelog): what changed in each release
- [Privacy](${BASE}/privacy): what is and is not collected or stored
- [Security](${BASE}/security): how files are handled and how to report a problem

${docsSection(DOCS_SITE_URL)}
## Optional

- [Terms](${BASE}/terms): terms of use
- [Sitemap](${BASE}/sitemap.xml)
`;

export const dynamic = "force-static";

export function GET() {
  return new Response(BODY, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
