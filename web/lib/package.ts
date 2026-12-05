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

/**
 * The file's name without its extension, as the engine's bundle does (the
 * part before the last dot, or "document"), made a safe single name: only the
 * last path segment, no leading dots, no control characters. Unicode stays.
 */
export function stemOf(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  const clean = base.replace(/[\u0000-\u001f\u007f]/g, "").replace(/^[.\s]+/, "");
  const dot = clean.lastIndexOf(".");
  const stem = (dot === -1 ? clean : clean.slice(0, dot)).trim();
  return stem.replace(/^\.+/, "") || "document";
}

export function markdownFile(result: ConvertResult): PackageFile {
  return { name: `${stemOf(result.filename)}.md`, data: strToU8(result.markdown) };
}

/** One `{stem}.md` per result. Clashing names become `{stem} (2).md`, `(3)`, and so on. */
export function zipAll(results: ConvertResult[]): Uint8Array {
  const taken = new Set<string>();
  const files: Record<string, Uint8Array> = {};
  for (const result of results) {
    const stem = stemOf(result.filename);
    let name = `${stem}.md`;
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
