import type { SearchEntry } from "./nav";

/**
 * Search results for the ⌘K dialog. Titles and descriptions match on the
 * client at once; full-text hits from /api/search (Fumadocs' Orama index
 * of every page's headings and text) are merged in when they arrive. Each
 * result is one page: title, section tag and description, plus the
 * heading it matched when the hit was inside the page.
 */
export type SearchResult = {
  key: string;
  url: string;
  title: string;
  section: string;
  description?: string;
  /** The heading or text line the full-text index matched, if any. */
  match?: string;
};

/** A hit from Fumadocs' search server (`SortedResult`), the fields used here. */
export type RemoteHit = { id: string; url: string; type: "page" | "heading" | "text"; content: string };

export const MAX_RESULTS = 12;

function normalise(value: string): string {
  return value.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").trim();
}

function score(entry: SearchEntry, words: string[]): number {
  const title = normalise(entry.title);
  const description = normalise(entry.description ?? "");
  const section = normalise(entry.section);
  let total = 0;
  for (const word of words) {
    if (title.startsWith(word)) total += 8;
    else if (new RegExp(`\\b${word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`).test(title)) total += 6;
    else if (title.includes(word)) total += 4;
    else if (description.includes(word)) total += 2;
    else if (section.includes(word)) total += 1;
    else return 0; // every word must match somewhere
  }
  return total;
}

function toResult(entry: SearchEntry, match?: string, url = entry.url): SearchResult {
  return { key: url, url, title: entry.title, section: entry.section, description: entry.description, match };
}

/** Pages whose title, description or section contain every word of the query, best first. */
export function rankLocal(entries: SearchEntry[], query: string): SearchResult[] {
  const words = normalise(query).split(/\s+/).filter(Boolean);
  if (words.length === 0) return entries.map((entry) => toResult(entry));
  return entries
    .map((entry, order) => ({ entry, order, value: score(entry, words) }))
    .filter((row) => row.value > 0)
    .sort((a, b) => b.value - a.value || a.order - b.order)
    .map((row) => toResult(row.entry));
}

/**
 * The line of a full-text hit worth showing: the first line containing a
 * word of the query (a table hit is the whole table, and its header row
 * proves nothing), without table pipes, separator rows or code ticks.
 */
export function snippet(content: string, query = ""): string {
  const words = normalise(query).split(/\s+/).filter((word) => word.length > 1);
  const lines = content
    .split("\n")
    .map((line) => line.replace(/[|`]/g, " ").replace(/\s+/g, " ").trim())
    .filter((line) => line && !/^[-:\s]+$/.test(line));
  const hit = words.length ? lines.find((line) => words.some((word) => normalise(line).includes(word))) : undefined;
  return (hit ?? lines[0] ?? "").slice(0, 120);
}

/**
 * Local results first, then full-text hits for pages not already listed
 * (a heading hit links to its anchor). A page found by its page hit takes
 * the first heading or text hit that follows it as its match, so a search
 * for a word in the body shows where it is. Hits for URLs the nav does not
 * know are dropped, so every result has a title, section and description.
 */
export function mergeResults(local: SearchResult[], hits: RemoteHit[], entries: SearchEntry[], query = ""): SearchResult[] {
  const byUrl = new Map(entries.map((entry) => [entry.url, entry]));
  const seen = new Set(local.map((result) => result.url.replace(/#.*$/, "")));
  const out = [...local];
  const added = new Map<string, number>();
  for (const hit of hits) {
    const page = hit.url.replace(/#.*$/, "") || "/";
    const entry = byUrl.get(page);
    if (!entry) continue;
    const match = hit.type === "page" ? undefined : snippet(hit.content, query) || undefined;
    const url = hit.type === "heading" ? hit.url : page;
    const at = added.get(page);
    if (at !== undefined) {
      if (match && !out[at].match) out[at] = toResult(entry, match, url);
      continue;
    }
    if (seen.has(page)) continue;
    seen.add(page);
    added.set(page, out.length);
    out.push(toResult(entry, match, url));
  }
  return out.slice(0, MAX_RESULTS);
}
