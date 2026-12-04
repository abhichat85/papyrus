"use client";

import { useEffect, useState } from "react";
import {
  PdfToolError,
  extractPages,
  imagesToPdf,
  mergePdfs,
  pageCount,
  rotatePages,
  type PageSize,
} from "@/lib/pdf-tools";
import { Choice, FileDrop, Notice, NumberField, Options, downloadBlob, humanSize, type PickedFile } from "./kit";

type Status = { tone: "info" | "error"; text: string } | null;

function pdfBlob(bytes: Uint8Array) {
  return new Blob([bytes as BlobPart], { type: "application/pdf" });
}

function stem(name: string) {
  return name.replace(/\.[^.]+$/, "") || "document";
}

/** Runs a PDF job, turning failures into a message the visitor can act on. */
function useJob() {
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<Status>(null);
  const run = async (job: () => Promise<string>) => {
    setBusy(true);
    setStatus(null);
    try {
      setStatus({ tone: "info", text: await job() });
    } catch (error) {
      setStatus({
        tone: "error",
        text: error instanceof PdfToolError ? error.message : "Something went wrong reading that file.",
      });
    } finally {
      setBusy(false);
    }
  };
  return { busy, status, run };
}

function usePageCount(file: PickedFile | undefined) {
  const [pages, setPages] = useState<number | null>(null);
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reset the page count when the file changes
    setPages(null);
    if (!file) return;
    pageCount(file.bytes).then(setPages, () => setPages(null));
  }, [file]);
  return pages;
}

export function MergePdf() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const { busy, status, run } = useJob();
  return (
    <div className="tool-body">
      <FileDrop accept="application/pdf,.pdf" multiple files={files} onChange={setFiles} hint="PDFs are merged in the order listed." />
      <div className="tool-run">
        <button
          type="button"
          className="btn"
          disabled={busy || files.length < 2}
          onClick={() =>
            run(async () => {
              const merged = await mergePdfs(files.map((f) => ({ name: f.name, bytes: f.bytes })));
              downloadBlob(pdfBlob(merged), "merged.pdf");
              return `Merged ${files.length} files into merged.pdf (${humanSize(merged.length)}).`;
            })
          }
        >
          {busy ? "Merging…" : "Merge and download"}
        </button>
      </div>
      {status && <Notice tone={status.tone}>{status.text}</Notice>}
    </div>
  );
}

export function ExtractPdfPages() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [spec, setSpec] = useState("");
  const pages = usePageCount(files[0]);
  const { busy, status, run } = useJob();
  return (
    <div className="tool-body">
      <FileDrop accept="application/pdf,.pdf" files={files} onChange={setFiles} hint="Pick the pages you want in a new PDF." />
      {files[0] && (
        <label className="tool-field">
          <span className="tool-label">Pages to keep{pages ? ` (this PDF has ${pages})` : ""}</span>
          <input className="tool-input" value={spec} onChange={(event) => setSpec(event.target.value)} placeholder="for example 1-3, 5, 8-" />
        </label>
      )}
      <div className="tool-run">
        <button
          type="button"
          className="btn"
          disabled={busy || !files[0] || !spec.trim()}
          onClick={() =>
            run(async () => {
              const { pdf, count } = await extractPages(files[0].bytes, spec);
              const name = `${stem(files[0].name)}-pages.pdf`;
              downloadBlob(pdfBlob(pdf), name);
              return `Saved ${count === 1 ? "1 page" : `${count} pages`} to ${name}.`;
            })
          }
        >
          {busy ? "Extracting…" : "Extract and download"}
        </button>
      </div>
      {status && <Notice tone={status.tone}>{status.text}</Notice>}
    </div>
  );
}

export function RotatePdf() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [turn, setTurn] = useState<"90" | "180" | "270">("90");
  const [spec, setSpec] = useState("");
  const pages = usePageCount(files[0]);
  const { busy, status, run } = useJob();
  return (
    <div className="tool-body">
      <FileDrop accept="application/pdf,.pdf" files={files} onChange={setFiles} hint="Turn every page, or just the ones you list." />
      <Options>
        <Choice
          label="Turn"
          value={turn}
          options={[
            { value: "90", label: "90° right" },
            { value: "180", label: "180°" },
            { value: "270", label: "90° left" },
          ]}
          onChange={setTurn}
        />
      </Options>
      {files[0] && (
        <label className="tool-field">
          <span className="tool-label">Pages to turn{pages ? ` (this PDF has ${pages})` : ""} — leave empty for all</span>
          <input className="tool-input" value={spec} onChange={(event) => setSpec(event.target.value)} placeholder="all pages" />
        </label>
      )}
      <div className="tool-run">
        <button
          type="button"
          className="btn"
          disabled={busy || !files[0]}
          onClick={() =>
            run(async () => {
              const out = await rotatePages(files[0].bytes, Number(turn) as 90 | 180 | 270, spec);
              const name = `${stem(files[0].name)}-rotated.pdf`;
              downloadBlob(pdfBlob(out), name);
              return `Saved ${name}.`;
            })
          }
        >
          {busy ? "Rotating…" : "Rotate and download"}
        </button>
      </div>
      {status && <Notice tone={status.tone}>{status.text}</Notice>}
    </div>
  );
}

/** PNG and JPEG embed directly; anything else the browser can show is redrawn as PNG. */
async function toEmbeddable(file: PickedFile): Promise<{ name: string; bytes: Uint8Array; type: "png" | "jpg" }> {
  if (file.type === "image/png") return { name: file.name, bytes: file.bytes, type: "png" };
  if (file.type === "image/jpeg") return { name: file.name, bytes: file.bytes, type: "jpg" };
  const bitmap = await createImageBitmap(new Blob([file.bytes as BlobPart], { type: file.type })).catch(() => {
    throw new PdfToolError(`${file.name} is not an image this browser can open.`);
  });
  const canvas = document.createElement("canvas");
  canvas.width = bitmap.width;
  canvas.height = bitmap.height;
  canvas.getContext("2d")?.drawImage(bitmap, 0, 0);
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
  if (!blob) throw new PdfToolError(`${file.name} could not be converted.`);
  return { name: file.name, bytes: new Uint8Array(await blob.arrayBuffer()), type: "png" };
}

export function ImagesToPdf() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [size, setSize] = useState<PageSize>("a4");
  const [margin, setMargin] = useState(24);
  const { busy, status, run } = useJob();
  return (
    <div className="tool-body">
      <FileDrop accept="image/*" multiple files={files} onChange={setFiles} hint="One image per page, in the order listed." />
      <Options>
        <Choice
          label="Page size"
          value={size}
          options={[
            { value: "a4", label: "A4" },
            { value: "letter", label: "Letter" },
            { value: "fit", label: "Fit each image" },
          ]}
          onChange={setSize}
        />
        <NumberField label="Margin" value={margin} onChange={setMargin} min={0} max={144} suffix="pt" />
      </Options>
      <div className="tool-run">
        <button
          type="button"
          className="btn"
          disabled={busy || !files.length}
          onClick={() =>
            run(async () => {
              const images = await Promise.all(files.map(toEmbeddable));
              const pdf = await imagesToPdf(images, size, Math.max(0, margin || 0));
              downloadBlob(pdfBlob(pdf), "images.pdf");
              return `Saved ${files.length === 1 ? "1 page" : `${files.length} pages`} to images.pdf (${humanSize(pdf.length)}).`;
            })
          }
        >
          {busy ? "Building…" : "Make PDF and download"}
        </button>
      </div>
      {status && <Notice tone={status.tone}>{status.text}</Notice>}
    </div>
  );
}
