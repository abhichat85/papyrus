/**
 * The docs' Markdown conventions (contract: callouts, steps, Read next,
 * code blocks, tables), turned into the site's components on the HTML
 * tree. This runs at the rehype stage, after Fumadocs has captured each
 * page's processed Markdown, so llms.txt and `/<page>.md` keep the plain
 * Markdown and only the rendered page changes.
 *
 * - `> **Note:** ...` (also Tip, Warning) becomes a labelled callout.
 * - An ordered list whose every item opens with a bold-only paragraph
 *   becomes a numbered step timeline.
 * - A final `## Read next` list of `[Title](page.md) — description` items
 *   becomes cards; each card carries a <docs-section> element that the
 *   page fills with the target's section label.
 * - Code blocks get their language as `data-language`; tables get a
 *   scrollable, labelled wrapper.
 * - The first paragraph (the page description, shown under the H1 by the
 *   layout) leaves the body.
 *
 * Typed loosely, like lib/remark.ts, so it needs no unified/hast imports.
 */
export type HNode = {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: HNode[];
};

const BLOCK_TAGS = new Set(["p", "pre", "ul", "ol", "div", "blockquote", "table", "figure", "h3", "h4", "h5", "h6", "hr"]);
const CALLOUTS: Record<string, "note" | "tip" | "warning"> = { note: "note", tip: "tip", warning: "warning" };

function el(tagName: string, properties: Record<string, unknown>, children: HNode[] = []): HNode {
  return { type: "element", tagName, properties, children };
}

function text(value: string): HNode {
  return { type: "text", value };
}

function isElement(node: HNode | undefined, tagName?: string): boolean {
  return !!node && node.type === "element" && (tagName === undefined || node.tagName === tagName);
}

function isBlank(node: HNode): boolean {
  return node.type === "text" && !(node.value ?? "").trim();
}

export function textOf(node: HNode): string {
  if (typeof node.value === "string") return node.value;
  return (node.children ?? []).map(textOf).join("");
}

function classes(node: HNode): string[] {
  // rehype-code writes `class`, remark-rehype writes `className`.
  const value = node.properties?.className ?? node.properties?.class;
  if (Array.isArray(value)) return value.map(String);
  if (typeof value === "string") return value.split(/\s+/);
  return [];
}

/** Children without whitespace-only text nodes. */
function solid(nodes: HNode[] | undefined): HNode[] {
  return (nodes ?? []).filter((node) => !isBlank(node));
}

// ── lede ─────────────────────────────────────────────────────────────

/** Drops the first top-level paragraph: the layout shows it under the H1. */
export function dropLede(tree: HNode) {
  const children = tree.children ?? [];
  const at = children.findIndex((node) => isElement(node, "p"));
  if (at !== -1) children.splice(at, 1);
}

// ── callouts ─────────────────────────────────────────────────────────

/** `**Note:**`, `**Note**:` and the same for Tip and Warning; null for any other quote. */
function calloutKind(blockquote: HNode): { kind: "note" | "tip" | "warning"; paragraph: HNode } | null {
  const paragraph = solid(blockquote.children)[0];
  if (!isElement(paragraph, "p")) return null;
  const first = paragraph.children?.[0];
  if (!first || !isElement(first, "strong")) return null;
  const label = textOf(first).trim();
  const match = /^(note|tip|warning)(:?)$/i.exec(label);
  if (!match) return null;
  const rest = paragraph.children?.[1];
  // Without a colon inside the bold, it must follow it: `**Note**: text`.
  if (!match[2] && !(rest?.type === "text" && /^\s*:/.test(rest.value ?? ""))) return null;
  return { kind: CALLOUTS[match[1].toLowerCase()], paragraph };
}

export function transformCallouts(tree: HNode) {
  visit(tree, (node, index, parent) => {
    if (!isElement(node, "blockquote")) return;
    const found = calloutKind(node);
    if (!found) return;
    const { kind, paragraph } = found;
    // Remove the bold label and the colon/space after it.
    const inline = paragraph.children!;
    inline.shift();
    if (inline[0]?.type === "text") {
      inline[0] = text((inline[0].value ?? "").replace(/^\s*:?\s*/, ""));
      if (!inline[0].value) inline.shift();
    }
    const body = solid(node.children).filter((child) => !(child === paragraph && inline.length === 0));
    const label = kind.toUpperCase();
    parent.children![index] = el("div", { className: ["callout", `callout--${kind}`], role: "note", ariaLabel: kind[0].toUpperCase() + kind.slice(1) }, [
      el("p", { className: ["callout-label"], ariaHidden: "true" }, [el("docs-icon", { name: kind }), text(label)]),
      el("div", { className: ["callout-body"] }, body),
    ]);
    return "skip";
  });
}

// ── steps ────────────────────────────────────────────────────────────

/** A step: the bold title and the blocks after it, or null if the item is not one. */
function stepOf(li: HNode): { title: HNode[]; body: HNode[] } | null {
  const children = solid(li.children);
  const [head, ...rest] = children;
  if (!head) return null;
  // Loose list: the title is a paragraph holding only bold text.
  if (isElement(head, "p")) {
    const inner = solid(head.children);
    if (inner.length !== 1 || !isElement(inner[0], "strong")) return null;
    return { title: inner[0].children ?? [], body: rest };
  }
  // Tight list: the bold text sits directly in the item, followed by blocks only.
  if (isElement(head, "strong") && rest.every((node) => node.type === "element" && BLOCK_TAGS.has(node.tagName!))) {
    return { title: head.children ?? [], body: rest };
  }
  return null;
}

export function transformSteps(tree: HNode) {
  visit(tree, (node, index, parent) => {
    if (!isElement(node, "ol")) return;
    const items = solid(node.children).filter((child) => isElement(child, "li"));
    if (items.length === 0) return;
    const steps = items.map(stepOf);
    if (steps.some((step) => step === null)) return;
    parent.children![index] = el(
      "ol",
      { className: ["steps"] },
      steps.map((step) =>
        el("li", { className: ["step"] }, [
          el("p", { className: ["step-title"] }, step!.title),
          ...(step!.body.length ? [el("div", { className: ["step-body"] }, step!.body)] : []),
        ]),
      ),
    );
    return "skip";
  });
}

// ── read next ────────────────────────────────────────────────────────

const READ_NEXT = /^read next$/i;
const DASH = /^\s*[—–]\s*/;

/** Strips links (cards are links already) and keeps their text. */
function unlink(nodes: HNode[]): HNode[] {
  return nodes.map((node) =>
    isElement(node, "a") ? el("span", {}, unlink(node.children ?? [])) : { ...node, children: node.children && unlink(node.children) },
  );
}

/** `[Title](href) — description` → its parts, or null. */
function readNextItem(li: HNode): { href: string; title: HNode[]; description: HNode[] } | null {
  let inline = solid(li.children);
  if (inline.length === 1 && isElement(inline[0], "p")) inline = inline[0].children ?? [];
  const [link, dash, ...more] = inline;
  if (!isElement(link, "a") || typeof link.properties?.href !== "string") return null;
  if (!dash || dash.type !== "text" || !DASH.test(dash.value ?? "")) return null;
  const lead = (dash.value ?? "").replace(DASH, "");
  return {
    href: link.properties.href,
    title: unlink(link.children ?? []),
    description: unlink([...(lead ? [text(lead)] : []), ...more]),
  };
}

export function transformReadNext(tree: HNode) {
  const children = tree.children ?? [];
  const at = children.findIndex((node) => isElement(node, "h2") && READ_NEXT.test(textOf(node).trim()));
  if (at === -1) return;
  const heading = children[at];
  heading.children = [text("What to read next")];
  for (let i = at + 1; i < children.length; i++) {
    const node = children[i];
    if (isElement(node, "h2")) break;
    if (!isElement(node, "ul")) continue;
    const items = solid(node.children).filter((child) => isElement(child, "li"));
    const parsed = items.map(readNextItem);
    if (items.length === 0 || parsed.some((item) => item === null)) continue;
    children[i] = el(
      "ul",
      { className: ["read-next"] },
      parsed.map((item) =>
        el("li", {}, [
          el("a", { className: ["read-next-card"], href: item!.href }, [
            el("docs-section", { href: item!.href }),
            el("span", { className: ["read-next-title"] }, [...item!.title, el("docs-icon", { name: "arrow-right" })]),
            el("span", { className: ["read-next-desc"] }, item!.description),
          ]),
        ]),
      ),
    );
  }
}

// ── code and tables ──────────────────────────────────────────────────

/** Puts a code block's language on its <pre> (rehype-code's `language-*` class on <code>). */
export function markCodeLanguage(tree: HNode) {
  visit(tree, (node) => {
    if (!isElement(node, "pre")) return;
    const code = (node.children ?? []).find((child) => isElement(child, "code"));
    const lang = [...classes(node), ...(code ? classes(code) : [])]
      .find((name) => name.startsWith("language-"))
      ?.slice("language-".length);
    if (lang) node.properties = { ...node.properties, dataLanguage: lang };
    return "skip";
  });
}

/** Wraps each table in a region that scrolls sideways on narrow screens and can take focus. */
export function wrapTables(tree: HNode) {
  visit(tree, (node, index, parent) => {
    if (!isElement(node, "table")) return;
    if (isElement(parent, "div") && classes(parent).includes("table-wrap")) return "skip";
    parent.children![index] = el("div", { className: ["table-wrap"], tabIndex: 0, role: "region", ariaLabel: "Table" }, [node]);
    return "skip";
  });
}

// ── walk ─────────────────────────────────────────────────────────────

type Visitor = (node: HNode, index: number, parent: HNode) => void | "skip";

function visit(tree: HNode, fn: Visitor) {
  const walk = (parent: HNode) => {
    const children = parent.children ?? [];
    for (let i = 0; i < children.length; i++) {
      const result = fn(children[i], i, parent);
      if (result !== "skip") walk(children[i]);
    }
  };
  walk(tree);
}

/** The plugin: every transform above, in an order that keeps them independent. */
export function rehypeDocsPage() {
  return (root: unknown) => {
    const tree = root as HNode;
    dropLede(tree);
    transformReadNext(tree);
    transformCallouts(tree);
    transformSteps(tree);
    markCodeLanguage(tree);
    wrapTables(tree);
  };
}
