import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { parseTabsConfig, type TabsConfig } from "./nav";

/**
 * content/tabs.json, read at build time. It is optional: without it (or if
 * it does not parse) the site has one tab holding every section.
 */
export function readTabsConfig(dir: string = path.join(process.cwd(), "content")): TabsConfig | null {
  const file = path.join(dir, "tabs.json");
  if (!existsSync(file)) return null;
  try {
    return parseTabsConfig(JSON.parse(readFileSync(file, "utf8")));
  } catch {
    return null;
  }
}
