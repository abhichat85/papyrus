import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { DOCS_DIR, listContentFiles } from "@/lib/content";
import { unified } from "unified";
import remarkParse from "remark-parse";
import remarkGfm from "remark-gfm";
import remarkRehype from "remark-rehype";
import { toHtml } from "hast-util-to-html";
import {
  dropLede,
  markCodeLanguage,
  rehypeDocsPage,
  transformCallouts,
  transformReadNext,
  transformSteps,
  wrapTables,
  type HNode,
} from "@/lib/rehype";

/** Markdown → HTML tree, as the MDX pipeline hands it to rehype (no highlighter). */
function hast(markdown: string): HNode {
  const processor = unified().use(remarkParse).use(remarkGfm).use(remarkRehype);
  return processor.runSync(processor.parse(markdown)) as unknown as HNode;
}

function html(markdown: string, ...transforms: ((tree: HNode) => void)[]): string {
  const tree = hast(markdown);
  for (const transform of transforms) transform(tree);
  return toHtml(tree as never).replace(/\n/g, "");
}

describe("callouts", () => {
  it("turns a Note, Tip or Warning blockquote into a labelled callout and drops the bold label", () => {
    for (const kind of ["Note", "Tip", "Warning"]) {
      const out = html(`> **${kind}:** Papyrus runs locally.\n>\n> Second paragraph.`, transformCallouts);
      expect(out).toContain(`class="callout callout--${kind.toLowerCase()}"`);
      expect(out).toContain(`role="note"`);
      expect(out).toContain(`aria-label="${kind}"`);
      expect(out).toContain(`${kind.toUpperCase()}</p>`);
      expect(out).toContain("<p>Papyrus runs locally.</p><p>Second paragraph.</p>");
      expect(out).not.toContain("<strong>");
      expect(out).not.toContain("<blockquote>");
    }
  });

  it("accepts the colon outside the bold", () => {
    expect(html("> **Tip**: use `--chunk`.", transformCallouts)).toContain("<p>use <code>--chunk</code>.</p>");
  });

  it("leaves any other blockquote as a quote", () => {
    for (const md of ["> Just a quote.", "> **Important:** not a callout kind.", "> **Note** without a colon."]) {
      const out = html(md, transformCallouts);
      expect(out).toContain("<blockquote>");
      expect(out).not.toContain("class=\"callout");
    }
  });

  it("keeps a callout whose label paragraph held nothing else", () => {
    const out = html("> **Warning:**\n>\n> The body is here.", transformCallouts);
    expect(out).toContain('<div class="callout-body"><p>The body is here.</p></div>');
  });
});

describe("steps", () => {
  const loose = [
    "1. **Clone and start**",
    "",
    "   Run the stack.",
    "",
    "   ```sh",
    "   docker compose up",
    "   ```",
    "",
    "2. **Open the playground**",
    "",
    "   Then the dashboard.",
  ].join("\n");

  it("turns an ordered list of bold-titled items into a step timeline", () => {
    const out = html(loose, transformSteps);
    expect(out).toContain('<ol class="steps">');
    expect(out.match(/<li class="step">/g)).toHaveLength(2);
    expect(out).toContain('<p class="step-title">Clone and start</p><div class="step-body"><p>Run the stack.</p><pre>');
    expect(out).toContain('<p class="step-title">Open the playground</p>');
  });

  it("handles a tight list where each item is only a bold title", () => {
    const out = html("1. **First**\n2. **Second**", transformSteps);
    expect(out).toContain('<ol class="steps"><li class="step"><p class="step-title">First</p></li>');
  });

  it("leaves ordinary ordered lists alone", () => {
    for (const md of ["1. one\n2. two", "1. **Bold** then text\n2. **Two**", "1. **One**\n2. plain"]) {
      const out = html(md, transformSteps);
      expect(out).not.toContain("steps");
      expect(out).toContain("<ol>");
    }
  });
});

describe("read next", () => {
  const md = [
    "Intro.",
    "",
    "## Usage",
    "",
    "- [Not](a.md) — a card",
    "",
    "## Read next",
    "",
    "- [Quickstart](/quickstart) — Install and convert a file in two minutes.",
    "- [The Document IR](/ir) — The one shape every parser emits, with `blocks` and [links](/x).",
  ].join("\n");

  it("turns the final Read next list into cards with a section slot", () => {
    const out = html(md, transformReadNext);
    expect(out).toContain('<h2>What to read next</h2><ul class="read-next">');
    expect(out).toContain('<a class="read-next-card" href="/quickstart"><docs-section href="/quickstart"></docs-section>');
    expect(out).toContain('<span class="read-next-title">Quickstart<docs-icon name="arrow-right"></docs-icon></span>');
    expect(out).toContain('<span class="read-next-desc">Install and convert a file in two minutes.</span>');
    // A link inside a description is unwrapped: no link inside a link.
    expect(out).toContain("with <code>blocks</code> and <span>links</span>.");
    // Lists outside the section stay lists.
    expect(out).toContain('<li><a href="a.md">Not</a> — a card</li>');
  });

  it("leaves the list alone when an item does not follow the pattern", () => {
    const out = html("## Read next\n\n- [A](/a) — fine\n- B without a link", transformReadNext);
    expect(out).not.toContain("read-next-card");
    expect(out).toContain("<h2>What to read next</h2>");
  });
});

describe("code, tables and the lede", () => {
  it("puts the language of a highlighted block on its <pre>", () => {
    const tree: HNode = {
      type: "root",
      children: [
        {
          type: "element",
          tagName: "pre",
          properties: { className: ["shiki"] },
          children: [{ type: "element", tagName: "code", properties: { className: ["language-bash"] }, children: [] }],
        },
      ],
    };
    markCodeLanguage(tree);
    expect(tree.children![0].properties!.dataLanguage).toBe("bash");
  });

  it("wraps each table in a focusable, labelled scroll region once", () => {
    const tree = hast("| a | b |\n| - | - |\n| 1 | 2 |");
    wrapTables(tree);
    wrapTables(tree);
    const out = toHtml(tree as never);
    expect(out.match(/table-wrap/g)).toHaveLength(1);
    expect(out).toContain('<div class="table-wrap" tabindex="0" role="region" aria-label="Table"><table>');
  });

  it("drops the first paragraph (the description) and nothing else", () => {
    expect(html("First one.\n\n## H\n\nSecond.", dropLede)).toBe("<h2>H</h2><p>Second.</p>");
  });

  it("runs every transform as one plugin", () => {
    const tree = hast("Desc.\n\n> **Note:** n\n\n1. **S**\n\n## Read next\n\n- [A](/a) — b");
    rehypeDocsPage()(tree);
    const out = toHtml(tree as never);
    expect(out).not.toContain("Desc.");
    expect(out).toContain("callout--note");
    expect(out).toContain('class="steps"');
    expect(out).toContain("read-next-card");
  });
});

describe("the real docs", () => {
  // Every page in docs/, through the same transforms, to catch a convention
  // the content uses in a shape these tests did not foresee.
  const files = listContentFiles();

  it.each(files)("%s: steps, callouts and Read next all render", (file) => {
    const markdown = readFileSync(path.join(DOCS_DIR, file), "utf8");
    const tree = hast(markdown);
    rehypeDocsPage()(tree);
    const out = toHtml(tree as never);
    if (/^1\. \*\*[^*]+\*\*\s*$/m.test(markdown)) expect(out).toContain('class="steps"');
    const callouts = markdown.match(/^> \*\*(Note|Tip|Warning):\*\*/gm)?.length ?? 0;
    expect(out.match(/class="callout callout--/g)?.length ?? 0).toBe(callouts);
    if (/^## Read next\s*$/m.test(markdown)) {
      expect(out).toContain("What to read next");
      expect(out).toContain('class="read-next-card"');
    }
  });
});

describe("code language from rehype-code", () => {
  it("reads the `class` property rehype-code writes", () => {
    const tree: HNode = {
      type: "root",
      children: [
        {
          type: "element",
          tagName: "pre",
          properties: { class: "shiki shiki-themes papyrus-light" },
          children: [{ type: "element", tagName: "code", properties: { class: "language-sh" }, children: [] }],
        },
      ],
    };
    markCodeLanguage(tree);
    expect(tree.children![0].properties!.dataLanguage).toBe("sh");
  });
});
