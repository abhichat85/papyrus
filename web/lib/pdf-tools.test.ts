import { PDFDocument, StandardFonts } from "pdf-lib";
import { describe, expect, it } from "vitest";
import { PdfToolError, extractPages, imagesToPdf, mergePdfs, pageCount, parsePageRanges, rotatePages } from "./pdf-tools";

async function pdf(pages: number, label = "Page"): Promise<Uint8Array> {
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  for (let i = 1; i <= pages; i += 1) {
    doc.addPage([300, 400]).drawText(`${label} ${i}`, { x: 40, y: 340, size: 18, font });
  }
  return doc.save();
}

// A 1×1 red PNG.
const PNG = Uint8Array.from(
  atob("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=="),
  (c) => c.charCodeAt(0),
);

describe("parsePageRanges", () => {
  it("reads pages, ranges and open ranges in the order written", () => {
    expect(parsePageRanges("3, 1-2, 5-", 6)).toEqual([2, 0, 1, 4, 5]);
  });

  it("explains out-of-range and backwards ranges", () => {
    expect(() => parsePageRanges("9", 4)).toThrow(/pages 1 to 4/);
    expect(() => parsePageRanges("4-2", 4)).toThrow(/backwards/);
    expect(() => parsePageRanges("abc", 4)).toThrow(PdfToolError);
  });
});

describe("PDF tools", () => {
  it("merges every page of every file, in order", async () => {
    const merged = await mergePdfs([
      { name: "a.pdf", bytes: await pdf(2, "A") },
      { name: "b.pdf", bytes: await pdf(3, "B") },
    ]);
    expect(await pageCount(merged)).toBe(5);
  });

  it("refuses to merge a single file", async () => {
    await expect(mergePdfs([{ name: "a.pdf", bytes: await pdf(1) }])).rejects.toThrow(/at least two/);
  });

  it("extracts the requested pages", async () => {
    const { pdf: out, count } = await extractPages(await pdf(6), "2, 4-5");
    expect(count).toBe(3);
    expect(await pageCount(out)).toBe(3);
  });

  it("rotates only the pages asked for", async () => {
    const out = await PDFDocument.load(await rotatePages(await pdf(3), 90, "2"));
    expect(out.getPages().map((p) => p.getRotation().angle)).toEqual([0, 90, 0]);
  });

  it("names the file that is not a PDF", async () => {
    await expect(
      mergePdfs([
        { name: "a.pdf", bytes: await pdf(1) },
        { name: "notes.txt", bytes: new TextEncoder().encode("hello") },
      ]),
    ).rejects.toThrow(/notes\.txt could not be read/);
  });

  it("puts each image on its own page", async () => {
    const out = await imagesToPdf(
      [
        { name: "a.png", bytes: PNG, type: "png" },
        { name: "b.png", bytes: PNG, type: "png" },
      ],
      "a4",
      36,
    );
    const doc = await PDFDocument.load(out);
    expect(doc.getPageCount()).toBe(2);
    expect(Math.round(doc.getPage(0).getWidth())).toBe(595);
  });
});
