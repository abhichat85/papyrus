import { llms, type LoaderConfig, type LoaderOutput } from "fumadocs-core/source";

const SUMMARY =
  "> Papyrus turns PDF, Word, PowerPoint, Excel, HTML and more into clean, structured Markdown for agents, indexes and evals, with no LLM in the conversion path. Papyrus Core is the open-source engine (CLI, Python library, MCP server, HTTP server, Docker); Papyrus Cloud is the hosted converter; Papyrus Dev is the hosted API (private beta, request access).";

/** `/llms.txt`: the docs' title, a summary, then every page by section as an absolute link. */
export async function renderLlmsIndex<C extends LoaderConfig>(source: LoaderOutput<C>, origin: string): Promise<string> {
  const index = await llms(source, {
    renderUrl: (item) => (item.url.startsWith("/") ? `${origin}${item.url}` : item.url),
  }).index();
  // The index opens with the root title (content/meta.json); the summary goes under it.
  const [title, ...rest] = index.trimStart().split("\n");
  return `${title}\n\n${SUMMARY}\n\n${rest.join("\n").trim().replace(/\n{3,}/g, "\n\n")}\n`;
}
