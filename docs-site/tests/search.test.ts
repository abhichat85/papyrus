import { describe, expect, it } from "vitest";
import type { SearchEntry } from "@/lib/nav";
import { mergeResults, rankLocal, snippet, type RemoteHit } from "@/lib/search";

const entries: SearchEntry[] = [
  { url: "/errors", title: "Errors", section: "More", description: "Every error code and what to do." },
  { url: "/dev/limits", title: "Papyrus Dev limits", section: "Papyrus Dev API", description: "Rate limits and quotas." },
  { url: "/quickstart", title: "Quickstart", section: "Start", description: "Install and convert a file." },
] as SearchEntry[];

const table = [
  "| Code          | HTTP | Meaning                         |",
  "| ------------- | ---- | ------------------------------- |",
  "| `parse_error` | 422  | The file could not be read.     |",
].join("\n");

describe("full-text search results", () => {
  it("lists a page found only by its body text, with the line that matched", () => {
    const hits: RemoteHit[] = [
      { id: "/errors", url: "/errors", type: "page", content: "Errors" },
      { id: "/errors#7", url: "/errors#codes", type: "text", content: table },
    ];
    const results = mergeResults(rankLocal(entries, "parse_error"), hits, entries, "parse_error");
    expect(results).toHaveLength(1);
    expect(results[0].url).toBe("/errors");
    expect(results[0].match).toBe("parse_error 422 The file could not be read.");
  });

  it("links a heading hit to its anchor", () => {
    const hits: RemoteHit[] = [
      { id: "/dev/limits", url: "/dev/limits", type: "page", content: "Papyrus Dev limits" },
      { id: "/dev/limits#3", url: "/dev/limits#busy", type: "heading", content: "Busy and slow uploads" },
    ];
    const [result] = mergeResults([], hits, entries, "busy");
    expect(result.url).toBe("/dev/limits#busy");
    expect(result.match).toBe("Busy and slow uploads");
  });

  it("keeps one result per page, local title matches first, and drops unknown pages", () => {
    const hits: RemoteHit[] = [
      { id: "/quickstart", url: "/quickstart", type: "page", content: "Quickstart" },
      { id: "/errors", url: "/errors", type: "page", content: "Errors" },
      { id: "/nowhere", url: "/nowhere", type: "page", content: "Nowhere" },
    ];
    const results = mergeResults(rankLocal(entries, "quickstart"), hits, entries, "quickstart");
    expect(results.map((r) => r.url)).toEqual(["/quickstart", "/errors"]);
  });
});

describe("snippet", () => {
  it("picks the line with the query, without table syntax", () => {
    expect(snippet(table, "parse_error")).toBe("parse_error 422 The file could not be read.");
  });

  it("falls back to the first real line", () => {
    expect(snippet("\n| --- |\nFirst line here.\nSecond.", "zzz")).toBe("First line here.");
  });
});
