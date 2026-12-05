import { FORMAT_PAGES, headingFor } from "./format-pages";
import { GITHUB, docsSiteUrl } from "./site";

/** The Formats section of /llms.txt: the formats page and every format page, from FORMAT_PAGES. */
export function formatsSection(base: string): string {
  const pages = FORMAT_PAGES.map((page) => `- [${headingFor(page)}](${base}/convert/${page.slug}): ${page.description}`);
  return ["## Formats", "", `- [Formats](${base}/formats): every format Papyrus reads, and what each keeps`, ...pages, ""].join("\n");
}

/**
 * The Docs section of /llms.txt. Once the docs site is deployed
 * (NEXT_PUBLIC_DOCS_URL), it points agents at the docs' own llms.txt,
 * which lists every page; until then, at the Markdown on GitHub.
 */
export function docsSection(docsUrl: string | undefined): string {
  const docs = docsSiteUrl(docsUrl);
  if (docs) {
    return `## Docs

- [Docs index for agents](${docs}/llms.txt): every page of the developer docs, by section
- [Quickstart](${docs}/quickstart): install Papyrus Core and convert a first file
- [Document IR](${docs}/ir): the intermediate representation every parser emits and every renderer reads
- [Errors](${docs}/errors): every error code, what causes it, how to fix it
- [Source and README](${GITHUB}): the code, issues and releases
`;
  }
  const github = `${GITHUB}/blob/main/docs`;
  return `## Docs

- [Document IR](${github}/IR.md): the intermediate representation every parser emits and every renderer reads
- [Errors](${github}/errors.md): every error code, what causes it, how to fix it
- [Source and README](${GITHUB}): install, CLI and MCP server
`;
}
