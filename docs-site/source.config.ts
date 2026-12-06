import { defineConfig, defineDocs } from "fumadocs-mdx/config";
import { metaSchema, pageSchema } from "fumadocs-core/source/schema";
import { DOCS_DIR_RELATIVE, listContentFiles } from "./lib/content";
import { rehypeToc } from "fumadocs-core/mdx-plugins";
import { remarkDocsPage } from "./lib/remark";
import { rehypeDocsPage } from "./lib/rehype";
import { papyrusCodeTheme } from "./lib/code-theme";

/**
 * The content is the repo's own docs/ folder, read in place. The file list
 * is explicit (lib/content.ts), so docs/superpowers, privacy-evidence.md
 * and MCP-LISTINGS.md never become pages. The pages have no frontmatter:
 * remarkDocsPage takes the title from the H1 and the description from the
 * first paragraph. The sidebar's sections come from content/meta.json.
 */
export const docs = defineDocs({
  dir: DOCS_DIR_RELATIVE,
  docs: {
    files: listContentFiles(),
    schema: pageSchema.partial({ title: true }),
    postprocess: { includeProcessedMarkdown: true },
  },
  meta: {
    files: [],
    schema: metaSchema,
  },
});

export default defineConfig({
  mdxOptions: {
    remarkPlugins: (plugins) => [remarkDocsPage, ...plugins],
    // The Markdown conventions become the site's components (lib/rehype.ts).
    // They run before the table of contents is read, so the TOC sees the
    // renamed "What to read next" heading.
    rehypePlugins: (plugins) => {
      const at = plugins.indexOf(rehypeToc);
      return at === -1 ? [...plugins, rehypeDocsPage] : [...plugins.slice(0, at), rehypeDocsPage, ...plugins.slice(at)];
    },
    // One light theme in the site's materials (lib/code-theme.ts); no dark
    // variant. The language class feeds the code block's label; no icons.
    rehypeCodeOptions: { themes: { light: papyrusCodeTheme }, addLanguageClass: true, icon: false },
  },
});
