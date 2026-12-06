import { strFromU8, unzipSync } from "fflate";
import { describe, expect, it } from "vitest";
import type { ConvertResult } from "./batch";
import golden from "./__golden__/sample-docx.json";
import { markdownFile, packageZip, stemOf, zipAll, zipEntryName } from "./package";

function r(filename: string, extra: Partial<ConvertResult> = {}): ConvertResult {
  return {
    markdown: `# ${filename}\n`,
    title: null,
    format: "pdf",
    detected_via: "magic",
    filename,
    sha256: "x",
    word_count: 1,
    block_count: 1,
    warnings: [],
    duration_ms: 1,
    chunks: [],
    ir: { a: 1 },
    manifest: { filename, outputs: [] },
    ...extra,
  };
}

function unzip(bytes: Uint8Array): Record<string, string> {
  return Object.fromEntries(Object.entries(unzipSync(bytes)).map(([k, v]) => [k, strFromU8(v)]));
}
const names = (bytes: Uint8Array) => Object.keys(unzipSync(bytes));
const withoutTimes = (text: string) => text.replace(/^converted_at:.*\n/m, "");
function withoutKeys(value: Record<string, unknown>, keys: string[]) {
  return Object.fromEntries(Object.entries(value).filter(([k]) => !keys.includes(k)));
}

const sample = golden.json as unknown as ConvertResult;
const bundle = golden.bundle as Record<string, unknown>;

// The same table is in tests/test_naming.py; keep them in step.
const NAME_CASES: [string, string][] = [
  ["report.pdf", "report"],
  ["manifest.pdf", "manifest-document"],
  ["MANIFEST.docx", "MANIFEST-document"],
  ["con.txt", "con_"],
  ["Lpt9.csv", "Lpt9_"],
  [".pdf", "document"],
  ["notes..md", "notes"],
  ["résumé.docx", "résumé"],
  ["README", "README"],
  ["Q3 report.final.pdf", "Q3 report.final"],
  ["com1", "com1_"],
  ["console.txt", "console"],
  ["manifest..pdf", "manifest-document"],
  ["manifest .pdf", "manifest-document"],
  ["con..txt", "con_"],
];

describe("stemOf", () => {
  it.each(NAME_CASES)("%s -> %s", (filename, stem) => {
    expect(stemOf(filename)).toBe(stem);
  });

  it("names files the way the engine's bundle does", () => {
    expect(stemOf("Q3 report.final.pdf")).toBe("Q3 report.final");
    expect(stemOf("README")).toBe("README");
    expect(stemOf("../evil.pdf")).toBe("evil");
    expect(stemOf("a/b.docx")).toBe("b");
    expect(stemOf("名前.pdf")).toBe("名前");
  });
  it("is always a safe single name", () => {
    expect(stemOf("a\\b\\c.pdf")).toBe("c");
    expect(stemOf("..\\..\\evil.pdf")).toBe("evil");
    expect(stemOf("bad\u0000na\u001fme.pdf")).toBe("badname");
    expect(stemOf("")).toBe("document");
    expect(stemOf("...")).toBe("document");
    expect(stemOf(".pdf")).toBe("document");
    expect(stemOf("dir/")).toBe("document");
  });
});

describe("zipEntryName", () => {
  it.each([
    ["sample.csv", "sample.csv.md"],
    ["sample.html", "sample.html.md"],
    ["notes..md", "notes.md.md"],
    ["manifest.json", "manifest-document.json.md"],
    ["", "document.md"],
  ])("%s -> %s", (filename, name) => {
    expect(zipEntryName(filename)).toBe(name);
  });
});

describe("downloads", () => {
  it("makes a .md file from the markdown", () => {
    const file = markdownFile(r("report.pdf"));
    expect(file.name).toBe("report.md");
    expect(strFromU8(file.data)).toBe("# report.pdf\n");
  });
  it("keeps the source extension, so files that share a stem stay apart", () => {
    expect(names(zipAll([r("sample.csv"), r("sample.html"), r("sample.pdf")]))).toEqual([
      "sample.csv.md",
      "sample.html.md",
      "sample.pdf.md",
    ]);
  });
  it("numbers a name only when the whole name repeats", () => {
    expect(names(zipAll([r("report.pdf"), r("x/report.pdf"), r("report.pdf")]))).toEqual([
      "report.pdf.md",
      "report.pdf (2).md",
      "report.pdf (3).md",
    ]);
  });
  it("treats names that differ only by case as clashing", () => {
    expect(names(zipAll([r("Report.pdf"), r("report.PDF")]))).toEqual(["Report.pdf.md", "report.PDF (2).md"]);
  });
  it("keeps Windows device names out of the entry names", () => {
    expect(names(zipAll([r("con.txt"), r("NUL.pdf"), r("lpt1.md")]))).toEqual(["con_.txt.md", "NUL_.pdf.md", "lpt1_.md.md"]);
  });
  it("never lets a generated name collide with a real one", () => {
    expect(names(zipAll([r("a.pdf"), r("a.pdf (2)"), r("a.pdf")]))).toEqual(["a.pdf.md", "a.pdf (2).md", "a.pdf (3).md"]);
  });
  it("writes hostile names as safe single entries", () => {
    const zip = zipAll(
      ["../evil.pdf", "a/b.docx", ".hidden", "名前.pdf", "noext", "trail.pdf. ", "x."].map((n) => r(n)),
    );
    expect(names(zip)).toEqual(["evil.pdf.md", "b.docx.md", "document.md", "名前.pdf.md", "noext.md", "trail.pdf.md", "x.md"]);
    for (const n of names(zip)) expect(n).not.toMatch(/[\\/]|^\./);
  });
  it("makes an empty zip for no results", () => {
    expect(names(zipAll([]))).toEqual([]);
  });
});

describe("packageZip", () => {
  it("builds the same package the engine bundles, ignoring timestamps", () => {
    const files = unzip(packageZip(sample));
    expect(Object.keys(files).sort()).toEqual(Object.keys(bundle).sort());
    expect(withoutTimes(files["sample.md"])).toBe(withoutTimes(bundle["sample.md"] as string));
    expect(JSON.parse(files["sample.json"])).toEqual(bundle["sample.json"]);
    expect(files["sample.chunks.jsonl"].endsWith("\n")).toBe(true);
    expect(files["sample.chunks.jsonl"].trim().split("\n").map((l) => JSON.parse(l))).toEqual(
      bundle["sample.chunks.jsonl"],
    );
    const ignore = ["converted_at", "duration_ms"];
    expect(withoutKeys(JSON.parse(files["manifest.json"]), ignore)).toEqual(
      withoutKeys(bundle["manifest.json"] as Record<string, unknown>, ignore),
    );
  });
  it("lists the files it wrote in the manifest, in order", () => {
    const files = unzip(packageZip(r("x.pdf", { chunks: [{ id: "c", index: 0, text: "t", heading_path: [], pages: [], token_estimate: 1 }] })));
    expect(JSON.parse(files["manifest.json"]).outputs).toEqual(["x.md", "x.json", "x.chunks.jsonl"]);
    expect(Object.keys(files)).toEqual(["x.md", "x.json", "x.chunks.jsonl", "manifest.json"]);
  });
  it("leaves out the chunks file when there are no chunks", () => {
    const files = unzip(packageZip(r("x.pdf")));
    expect(Object.keys(files)).toEqual(["x.md", "x.json", "manifest.json"]);
    expect(JSON.parse(files["manifest.json"]).outputs).toEqual(["x.md", "x.json"]);
  });
  it("uses a safe stem for hostile names", () => {
    expect(Object.keys(unzip(packageZip(r("../evil.pdf")))).sort()).toEqual(["evil.json", "evil.md", "manifest.json"]);
  });
});
