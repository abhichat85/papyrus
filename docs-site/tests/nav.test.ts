import { mkdtempSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  HOME,
  activeTab,
  buildNav,
  locate,
  neighbours,
  parseTabsConfig,
  readingOrder,
  searchEntries,
  sectionLabelOf,
  type PageInfo,
  type TreeNode,
} from "@/lib/nav";
import { readTabsConfig } from "@/lib/tabs";

const pages = new Map<string, PageInfo>([
  ["/quickstart", { title: "Quickstart", description: "Convert a file." }],
  ["/installation", { title: "Installation", description: "Install it." }],
  ["/cli", { title: "CLI", description: "Every command." }],
  ["/dev/keys", { title: "Keys", description: "API keys." }],
  ["/guides/ci", { title: "Documents in CI", description: "Check docs in CI." }],
]);

const tree: TreeNode[] = [
  { type: "separator", name: "Get started" },
  { type: "page", name: "Quickstart", url: "/quickstart" },
  { type: "page", name: "Installation", url: "/installation" },
  { type: "separator", name: "Use Papyrus" },
  { type: "folder", name: "Guides", children: [{ type: "page", name: "Documents in CI", url: "/guides/ci" }] },
  { type: "separator", name: "Interfaces" },
  { type: "page", name: "CLI", url: "/cli" },
  { type: "separator", name: "Papyrus Dev API" },
  { type: "page", name: "Keys", url: "/dev/keys" },
  { type: "separator", name: "More" },
  { type: "page", name: "IR schema", url: "/ir.schema.json" },
  { type: "page", name: "Changelog", url: "https://github.com/abhichat85/papyrus/blob/main/CHANGELOG.md", external: true },
];

const config = parseTabsConfig({
  tabs: [
    { name: "Documentation", sections: ["Get started", "Use Papyrus"] },
    { name: "Reference", sections: ["Interfaces", "Papyrus Dev API", "More"] },
  ],
  icons: { "Get started": "rocket", Interfaces: "terminal", "Papyrus Dev API": "key", More: "nope" },
});

describe("nav", () => {
  const nav = buildNav(tree, pages, config);

  it("splits sections into the tabs tabs.json names, with icons", () => {
    expect(nav.map((t) => t.name)).toEqual(["Documentation", "Reference"]);
    expect(nav[0].sections.map((s) => s.name)).toEqual(["Get started", "Use Papyrus"]);
    expect(nav[1].sections.map((s) => [s.name, s.icon])).toEqual([
      ["Interfaces", "terminal"],
      ["Papyrus Dev API", "key"],
      ["More", "book"], // unknown icon names fall back
    ]);
    expect(nav[0].url).toBe("/");
    expect(nav[1].url).toBe("/cli");
  });

  it("puts the Introduction (the home route) first, once", () => {
    expect(nav[0].sections[0].items[0]).toMatchObject({ title: "Introduction", url: "/", isPage: true });
    const withIntro = buildNav([{ type: "separator", name: "Get started" }, { type: "page", name: "Introduction", url: "/" }, ...tree.slice(1)], pages, config);
    expect(readingOrder(withIntro).filter((e) => e.item.url === "/")).toHaveLength(1);
  });

  it("flattens folders and keeps descriptions", () => {
    expect(locate(nav, "/guides/ci")?.item).toMatchObject({ title: "Documents in CI", description: "Check docs in CI." });
    expect(locate(nav, "/guides/ci")?.section.name).toBe("Use Papyrus");
  });

  it("treats the schema and the changelog as links, not pages", () => {
    const more = nav[1].sections[2].items;
    expect(more.map((i) => [i.url, i.isPage, i.external])).toEqual([
      ["/ir.schema.json", false, false],
      ["https://github.com/abhichat85/papyrus/blob/main/CHANGELOG.md", false, true],
    ]);
    expect(readingOrder(nav).map((e) => e.item.url)).toEqual(["/", "/quickstart", "/installation", "/guides/ci", "/cli", "/dev/keys"]);
  });

  it("finds previous and next across sections and tabs", () => {
    expect(neighbours(nav, "/").previous).toBeNull();
    expect(neighbours(nav, "/").next?.item.url).toBe("/quickstart");
    expect(neighbours(nav, "/guides/ci").next?.item.url).toBe("/cli");
    expect(neighbours(nav, "/dev/keys").next).toBeNull();
    expect(neighbours(nav, "/nope")).toEqual({ previous: null, next: null });
  });

  it("knows each page's tab and section label", () => {
    expect(activeTab(nav, "/dev/keys").name).toBe("Reference");
    expect(activeTab(nav, "/unknown").name).toBe("Documentation");
    expect(sectionLabelOf(nav, "/cli#options")).toBe("Interfaces");
    expect(sectionLabelOf(nav, "/missing")).toBeUndefined();
  });

  it("gives search one entry per page with its section", () => {
    const entries = searchEntries(nav);
    expect(entries).toHaveLength(6);
    expect(entries.find((e) => e.url === "/dev/keys")).toEqual({
      title: "Keys",
      url: "/dev/keys",
      section: "Papyrus Dev API",
      tab: "Reference",
      description: "API keys.",
    });
  });

  it("without tabs.json, shows one tab with every section", () => {
    const single = buildNav(tree, pages, null);
    expect(single).toHaveLength(1);
    expect(single[0].sections.map((s) => s.name)).toEqual(["Get started", "Use Papyrus", "Interfaces", "Papyrus Dev API", "More"]);
    expect(single[0].sections.every((s) => s.icon === "book")).toBe(true);
  });

  it("puts a section tabs.json does not name into the first tab", () => {
    const partial = buildNav(tree, pages, parseTabsConfig({ tabs: [{ name: "Reference", sections: ["Interfaces"] }] }));
    expect(partial[0].sections.map((s) => s.name)).toEqual(["Interfaces", "Get started", "Use Papyrus", "Papyrus Dev API", "More"]);
  });

  it("gives the home a description even when meta.json lists it", () => {
    const listed = buildNav([{ type: "page", name: "Introduction", url: "/" }], new Map(), null);
    expect(listed[0].sections[0].items[0].description).toBe(HOME.description);
  });
});

describe("tabs.json", () => {
  it("rejects malformed configs", () => {
    for (const bad of [null, 1, {}, { tabs: [] }, { tabs: [{ name: 1, sections: [] }] }, { tabs: [{ name: "A" }] }]) {
      expect(parseTabsConfig(bad)).toBeNull();
    }
  });

  it("is optional on disk, and a broken file falls back to one tab", () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), "tabs-"));
    expect(readTabsConfig(dir)).toBeNull();
    writeFileSync(path.join(dir, "tabs.json"), "{ not json");
    expect(readTabsConfig(dir)).toBeNull();
    writeFileSync(path.join(dir, "tabs.json"), JSON.stringify({ tabs: [{ name: "A", sections: ["B"] }] }));
    expect(readTabsConfig(dir)).toEqual({ tabs: [{ name: "A", sections: ["B"] }], icons: undefined });
  });
});
