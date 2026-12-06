/**
 * Downloads: one .md per result, "Download all" as a ZIP, and the agent
 * package. Pure logic. The package is the same set of files the engine writes
 * for `response_format=bundle`, so what a person downloads from the site and
 * what an agent gets from the API are interchangeable.
 */
import { strToU8, zipSync } from "fflate";
import type { ConvertResult } from "./batch";

export type PackageFile = { name: string; data: Uint8Array };

const ZIP_LEVEL = 6;

const RESERVED = new Set(["con", "prn", "aux", "nul"]);
for (let n = 1; n <= 9; n += 1) {
  RESERVED.add(`com${n}`);
  RESERVED.add(`lpt${n}`);
}

/**
 * The stem a package uses for a file, the same rules as the engine's
 * `bundle_stem` (src/papyrus/naming.py): the last extension removed; empty
 * becomes "document"; `manifest` would let `{stem}.json` overwrite
 * `manifest.json`, so it becomes `manifest-document`; Windows device names get
 * a trailing underscore; trailing dots and spaces go. Only the last path
 * segment is kept and control characters dropped, so it is always one safe
 * name. Unicode stays.
 */
export function stemOf(filename: string): string {
  const base = (filename.split(/[\\/]/).pop() ?? "").replace(/[\u0000-\u001f\u007f]/g, "");
  const dot = base.lastIndexOf(".");
  const stem = (dot === -1 ? base : base.slice(0, dot)).replace(/[. ]+$/, "");
  if (stem === "") return "document";
  const lower = stem.toLowerCase();
  if (lower === "manifest") return `${stem}-document`;
  return RESERVED.has(lower) ? `${stem}_` : stem;
}

export function markdownFile(result: ConvertResult): PackageFile {
  return { name: `${stemOf(result.filename)}.md`, data: strToU8(result.markdown) };
}

/**
 * The name a result gets inside "Download all": the source's own extension
 * kept before `.md` (`report.pdf.md`, `report.docx.md`), so files that share
 * a stem stay apart. The stem follows `stemOf`'s rules; the extension keeps
 * only what is safe in a name.
 */
export function zipEntryName(filename: string): string {
  const base = (filename.split(/[\\/]/).pop() ?? "").replace(/[\u0000-\u001f\u007f]/g, "");
  const dot = base.lastIndexOf(".");
  const extension = dot > 0 ? base.slice(dot).replace(/[. ]+$/, "") : "";
  return `${stemOf(filename)}${extension.length > 1 ? extension : ""}.md`;
}

/** One `{stem}.{ext}.md` per result. A name still taken becomes `{stem}.{ext} (2).md`, `(3)`, and so on. */
export function zipAll(results: ConvertResult[]): Uint8Array {
  const taken = new Set<string>();
  const files: Record<string, Uint8Array> = {};
  for (const result of results) {
    const first = zipEntryName(result.filename);
    const stem = first.slice(0, -".md".length);
    let name = first;
    // Compared case-insensitively: Windows and macOS would merge names that differ only by case.
    for (let n = 2; taken.has(name.toLowerCase()); n += 1) name = `${stem} (${n}).md`;
    taken.add(name.toLowerCase());
    files[name] = strToU8(result.markdown);
  }
  return zipSync(files, { level: ZIP_LEVEL });
}

/** The engine's bundle: Markdown, IR, chunks when there are any, then the manifest listing them. */
export function packageZip(result: ConvertResult): Uint8Array {
  const stem = stemOf(result.filename);
  const files: Record<string, Uint8Array> = {
    [`${stem}.md`]: strToU8(result.markdown),
    [`${stem}.json`]: strToU8(JSON.stringify(result.ir, null, 2)),
  };
  if (result.chunks?.length) {
    files[`${stem}.chunks.jsonl`] = strToU8(result.chunks.map((c) => JSON.stringify(c)).join("\n") + "\n");
  }
  const manifest = { ...result.manifest, outputs: Object.keys(files) };
  files["manifest.json"] = strToU8(JSON.stringify(manifest, null, 2));
  return zipSync(files, { level: ZIP_LEVEL });
}
