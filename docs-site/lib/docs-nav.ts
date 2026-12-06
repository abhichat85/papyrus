import { source } from "./source";
import { readTabsConfig } from "./tabs";
import { buildNav, type NavTab, type PageInfo, type TreeNode } from "./nav";

let cached: NavTab[] | undefined;

/** The site's nav, from the loaded docs and content/tabs.json. Server only. */
export function getNav(): NavTab[] {
  if (cached && process.env.NODE_ENV === "production") return cached;
  const pages = new Map<string, PageInfo>(
    source.getPages().map((page) => [page.url, { title: page.data.title ?? page.url, description: page.data.description }]),
  );
  cached = buildNav(source.getPageTree().children as TreeNode[], pages, readTabsConfig());
  return cached;
}
