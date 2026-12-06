/**
 * The site's navigation model: tabs, then sections, then pages. Built from
 * the Fumadocs page tree (content/meta.json gives the sections and order)
 * and content/tabs.json (which sections belong to which tab, and each
 * section's icon). Browser-safe and pure, so the layout, the search index
 * and the tests all share it.
 */

/** The shell's icon set (components/icons.tsx). tabs.json names one per section. */
export const ICON_NAMES = ["rocket", "wrench", "layers", "terminal", "key", "book"] as const;
export type IconName = (typeof ICON_NAMES)[number];

export type NavItem = {
  title: string;
  url: string;
  description?: string;
  /** A page of the site (has prev/next, breadcrumbs); otherwise a plain link. */
  isPage: boolean;
  external: boolean;
};

export type NavSection = { name: string; icon: IconName; items: NavItem[] };
export type NavTab = { name: string; url: string; sections: NavSection[] };

export type TabsConfig = {
  tabs: { name: string; sections: string[] }[];
  icons?: Record<string, string>;
};

/** The parts of a Fumadocs page-tree node this module reads. */
export type TreeNode =
  | { type: "separator"; name?: unknown }
  | { type: "page"; name: unknown; url: string; external?: boolean }
  | { type: "folder"; name: unknown; index?: { type: "page"; name: unknown; url: string; external?: boolean }; children: TreeNode[] };

export type PageInfo = { title: string; description?: string };

export const HOME = {
  title: "Introduction",
  url: "/",
  description: "What Papyrus is, what a real conversion looks like, and where everything in these docs lives.",
};

const DEFAULT_TAB = "Documentation";

function nameOf(value: unknown): string {
  return typeof value === "string" ? value : value == null ? "" : String(value);
}

function isIcon(value: unknown): value is IconName {
  return typeof value === "string" && (ICON_NAMES as readonly string[]).includes(value);
}

/** tabs.json as read from disk, or null when it is missing or malformed. */
export function parseTabsConfig(raw: unknown): TabsConfig | null {
  if (!raw || typeof raw !== "object") return null;
  const tabs = (raw as { tabs?: unknown }).tabs;
  if (!Array.isArray(tabs) || tabs.length === 0) return null;
  const parsed: TabsConfig["tabs"] = [];
  for (const tab of tabs) {
    if (!tab || typeof tab !== "object") return null;
    const { name, sections } = tab as { name?: unknown; sections?: unknown };
    if (typeof name !== "string" || !Array.isArray(sections)) return null;
    parsed.push({ name, sections: sections.filter((s): s is string => typeof s === "string") });
  }
  const icons = (raw as { icons?: unknown }).icons;
  return {
    tabs: parsed,
    icons: icons && typeof icons === "object" ? (icons as Record<string, string>) : undefined,
  };
}

/**
 * @param tree - the page tree's top-level nodes (separators, pages, folders)
 * @param pages - every page of the site by URL, with title and description
 * @param config - tabs.json, or null: one tab holds every section
 */
export function buildNav(tree: TreeNode[], pages: Map<string, PageInfo>, config: TabsConfig | null): NavTab[] {
  const sections: { name: string; items: NavItem[] }[] = [];
  const toItem = (node: { name: unknown; url: string; external?: boolean }): NavItem => {
    const page = pages.get(node.url);
    const external = node.external ?? /^[a-z][a-z0-9+.-]*:/i.test(node.url);
    return {
      title: nameOf(node.name) || page?.title || node.url,
      url: node.url,
      description: page?.description,
      isPage: !external && (pages.has(node.url) || node.url === HOME.url),
      external,
    };
  };
  const current = () => {
    if (sections.length === 0) sections.push({ name: "", items: [] });
    return sections[sections.length - 1];
  };
  const walk = (nodes: TreeNode[]) => {
    for (const node of nodes) {
      if (node.type === "separator") sections.push({ name: nameOf(node.name), items: [] });
      else if (node.type === "page") current().items.push(toItem(node));
      else if (node.type === "folder") {
        if (node.index) current().items.push(toItem(node.index));
        walk(node.children);
      }
    }
  };
  walk(tree);

  // Pages before the first separator join the first named section.
  if (sections.length > 1 && sections[0].name === "") {
    const [loose] = sections.splice(0, 1);
    sections[0].items.unshift(...loose.items);
  }
  const named = sections.filter((s) => s.items.length > 0);

  // The Introduction is the home route, built by the shell, not a docs file.
  const all = named.flatMap((s) => s.items);
  if (!all.some((item) => item.url === HOME.url)) {
    const intro: NavItem = { ...HOME, isPage: true, external: false };
    if (named.length === 0) named.push({ name: "Get started", items: [intro] });
    else named[0].items.unshift(intro);
  } else {
    for (const item of all) if (item.url === HOME.url) item.description ??= HOME.description;
  }

  const icon = (name: string): IconName => {
    const key = config?.icons?.[name];
    return isIcon(key) ? key : "book";
  };
  const toSection = (s: { name: string; items: NavItem[] }): NavSection => ({ ...s, icon: icon(s.name) });

  let tabs: { name: string; sections: NavSection[] }[];
  if (!config) {
    tabs = [{ name: DEFAULT_TAB, sections: named.map(toSection) }];
  } else {
    const byName = new Map(named.map((s) => [s.name, s]));
    const placed = new Set<string>();
    tabs = config.tabs.map((tab) => ({
      name: tab.name,
      sections: tab.sections.flatMap((name) => {
        const section = byName.get(name);
        if (!section || placed.has(name)) return [];
        placed.add(name);
        return [toSection(section)];
      }),
    }));
    // A section tabs.json does not name still shows: it joins the first tab.
    const unplaced = named.filter((s) => !placed.has(s.name)).map(toSection);
    if (unplaced.length) tabs[0].sections.push(...unplaced);
    tabs = tabs.filter((tab) => tab.sections.length > 0);
  }

  return tabs.map((tab) => ({
    ...tab,
    url: tab.sections.flatMap((s) => s.items).find((i) => i.isPage)?.url ?? HOME.url,
  }));
}

export type Located = { tab: NavTab; section: NavSection; item: NavItem };

/** Where a URL sits in the nav: its tab, section and item. */
export function locate(nav: NavTab[], url: string): Located | null {
  for (const tab of nav) {
    for (const section of tab.sections) {
      const item = section.items.find((i) => i.url === url);
      if (item) return { tab, section, item };
    }
  }
  return null;
}

/** The tab a URL belongs to; the first tab for anything unknown. */
export function activeTab(nav: NavTab[], url: string): NavTab {
  return locate(nav, url)?.tab ?? nav[0];
}

/** Every page in reading order (tabs, then sections), without plain links. */
export function readingOrder(nav: NavTab[]): Located[] {
  return nav.flatMap((tab) =>
    tab.sections.flatMap((section) =>
      section.items.filter((item) => item.isPage).map((item) => ({ tab, section, item })),
    ),
  );
}

/** The pages before and after a URL in reading order. */
export function neighbours(nav: NavTab[], url: string): { previous: Located | null; next: Located | null } {
  const order = readingOrder(nav);
  const at = order.findIndex((entry) => entry.item.url === url);
  if (at === -1) return { previous: null, next: null };
  return { previous: order[at - 1] ?? null, next: order[at + 1] ?? null };
}

/** The section label of a page, for "What to read next" cards. */
export function sectionLabelOf(nav: NavTab[], href: string): string | undefined {
  const path = href.replace(/[?#].*$/, "") || "/";
  return locate(nav, path)?.section.name || undefined;
}

/** One entry per page, for the search dialog. */
export type SearchEntry = { title: string; url: string; section: string; tab: string; description?: string };

export function searchEntries(nav: NavTab[]): SearchEntry[] {
  return readingOrder(nav).map(({ tab, section, item }) => ({
    title: item.title,
    url: item.url,
    section: section.name,
    tab: tab.name,
    description: item.description,
  }));
}
