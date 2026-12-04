/**
 * PDF editing for the free tools, done entirely in the browser with
 * pdf-lib: the file never leaves the visitor's machine.
 */

import { PDFDocument, degrees } from "pdf-lib";

export class PdfToolError extends Error {}

async function open(bytes: Uint8Array, name = "This PDF"): Promise<PDFDocument> {
  try {
    return await PDFDocument.load(bytes, { updateMetadata: false });
  } catch (error) {
    const message = (error as Error).message || "";
    if (/encrypt/i.test(message)) {
      throw new PdfToolError(`${name} is password-protected. Remove the password, then try again.`);
    }
    throw new PdfToolError(`${name} could not be read as a PDF.`);
  }
}

export async function pageCount(bytes: Uint8Array): Promise<number> {
  return (await open(bytes)).getPageCount();
}

export async function mergePdfs(files: { name: string; bytes: Uint8Array }[]): Promise<Uint8Array> {
  if (files.length < 2) throw new PdfToolError("Add at least two PDFs to merge.");
  const out = await PDFDocument.create();
  for (const file of files) {
    const source = await open(file.bytes, file.name);
    const pages = await out.copyPages(source, source.getPageIndices());
    pages.forEach((page) => out.addPage(page));
  }
  return out.save();
}

/**
 * "1-3, 5, 8-" → zero-based page indices, in the order written. An open
 * range runs to the last page. Out-of-range or reversed ranges are errors
 * the visitor can fix, not silently dropped pages.
 */
export function parsePageRanges(spec: string, total: number): number[] {
  const indices: number[] = [];
  const parts = spec
    .split(/[,;\s]+/)
    .map((part) => part.trim())
    .filter(Boolean);
  if (!parts.length) throw new PdfToolError("Say which pages, for example 1-3, 5.");
  for (const part of parts) {
    const match = /^(\d+)?(?:\s*([-–])\s*(\d+)?)?$/.exec(part);
    if (!match || (!match[1] && !match[3])) throw new PdfToolError(`“${part}” is not a page or a range.`);
    const start = match[1] ? Number(match[1]) : 1;
    const end = match[2] ? (match[3] ? Number(match[3]) : total) : start;
    if (start < 1 || end > total) throw new PdfToolError(`This PDF has pages 1 to ${total}; “${part}” is outside that.`);
    if (end < start) throw new PdfToolError(`“${part}” runs backwards.`);
    for (let page = start; page <= end; page += 1) indices.push(page - 1);
  }
  return indices;
}

export async function extractPages(bytes: Uint8Array, spec: string): Promise<{ pdf: Uint8Array; count: number }> {
  const source = await open(bytes);
  const indices = parsePageRanges(spec, source.getPageCount());
  const out = await PDFDocument.create();
  const pages = await out.copyPages(source, indices);
  pages.forEach((page) => out.addPage(page));
  return { pdf: await out.save(), count: indices.length };
}

export async function rotatePages(bytes: Uint8Array, turn: 90 | 180 | 270, spec: string): Promise<Uint8Array> {
  const doc = await open(bytes);
  const indices = spec.trim() ? new Set(parsePageRanges(spec, doc.getPageCount())) : null;
  doc.getPages().forEach((page, index) => {
    if (indices && !indices.has(index)) return;
    page.setRotation(degrees((page.getRotation().angle + turn) % 360));
  });
  return doc.save();
}

export type PageSize = "fit" | "a4" | "letter";

const SIZES: Record<Exclude<PageSize, "fit">, [number, number]> = { a4: [595.28, 841.89], letter: [612, 792] };

/** PNG and JPEG images, one per page. Other formats are converted first by the caller. */
export async function imagesToPdf(
  images: { name: string; bytes: Uint8Array; type: "png" | "jpg" }[],
  size: PageSize,
  margin: number,
): Promise<Uint8Array> {
  if (!images.length) throw new PdfToolError("Add at least one image.");
  const doc = await PDFDocument.create();
  for (const image of images) {
    let embedded;
    try {
      embedded = image.type === "png" ? await doc.embedPng(image.bytes) : await doc.embedJpg(image.bytes);
    } catch {
      throw new PdfToolError(`${image.name} could not be read as an image.`);
    }
    const { width, height } = embedded;
    if (size === "fit") {
      const page = doc.addPage([width + margin * 2, height + margin * 2]);
      page.drawImage(embedded, { x: margin, y: margin, width, height });
      continue;
    }
    // Paper sizes turn to landscape for landscape images.
    let [pageWidth, pageHeight] = SIZES[size];
    if (width > height) [pageWidth, pageHeight] = [pageHeight, pageWidth];
    const scale = Math.min((pageWidth - margin * 2) / width, (pageHeight - margin * 2) / height, 1);
    const page = doc.addPage([pageWidth, pageHeight]);
    page.drawImage(embedded, {
      x: (pageWidth - width * scale) / 2,
      y: (pageHeight - height * scale) / 2,
      width: width * scale,
      height: height * scale,
    });
  }
  return doc.save();
}
