"use client";

import { useEffect, useMemo, useState } from "react";
import { EXTENSION, FORMAT_LABEL, renamed, resizeSize, targetSize, type ImageFormat } from "@/lib/image-tools";
import { Check, Choice, FileDrop, Notice, NumberField, Options, downloadBlob, humanSize, type PickedFile } from "./kit";

type Result = { blob: Blob; url: string; width: number; height: number; name: string };

const FORMATS: { value: ImageFormat; label: string }[] = [
  { value: "image/jpeg", label: "JPG" },
  { value: "image/webp", label: "WebP" },
  { value: "image/png", label: "PNG" },
];

/**
 * Formats this browser can save from a canvas. Safari reads WebP but
 * cannot write it, so WebP is offered only where it actually works.
 */
function useSavableFormats(): ImageFormat[] | null {
  const [formats, setFormats] = useState<ImageFormat[] | null>(null);
  useEffect(() => {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 1;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- canvas support is only knowable in the browser, after hydration
    setFormats(FORMATS.map((f) => f.value).filter((type) => canvas.toDataURL(type).startsWith(`data:${type}`)));
  }, []);
  return formats;
}

/** Decode in the browser; a format the browser cannot open gets a plain message. */
async function decode(file: PickedFile): Promise<ImageBitmap> {
  try {
    return await createImageBitmap(new Blob([file.bytes as BlobPart], { type: file.type }));
  } catch {
    throw new Error(
      /heic|heif/i.test(file.type + file.name)
        ? "This browser cannot open HEIC photos. Safari can, or export the photo as JPG first."
        : `${file.name} is not an image this browser can open.`,
    );
  }
}

async function render(
  bitmap: ImageBitmap,
  size: { width: number; height: number },
  format: ImageFormat,
  quality: number,
): Promise<Blob> {
  const canvas = document.createElement("canvas");
  canvas.width = size.width;
  canvas.height = size.height;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("This browser cannot draw images.");
  // JPG has no transparency: put a white sheet behind, not black.
  if (format === "image/jpeg") {
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, size.width, size.height);
  }
  context.imageSmoothingQuality = "high";
  context.drawImage(bitmap, 0, 0, size.width, size.height);
  const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, format, quality));
  if (!blob || (format !== "image/png" && blob.type !== format)) {
    throw new Error(`This browser cannot save ${FORMAT_LABEL[format]} images. Try another format.`);
  }
  return blob;
}

/**
 * Re-renders whenever the file or a setting changes, so the preview and
 * the size comparison are always for what will be downloaded.
 */
function useImageJob(
  file: PickedFile | undefined,
  plan: (bitmap: ImageBitmap) => { size: { width: number; height: number }; format: ImageFormat; quality: number; suffix: string },
  deps: unknown[],
) {
  const [result, setResult] = useState<Result | null>(null);
  const [original, setOriginal] = useState<{ width: number; height: number } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let cancelled = false;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- reset derived state when the input file changes
    setError(null);
    if (!file) {
      setResult(null);
      setOriginal(null);
      return;
    }
    (async () => {
      try {
        const bitmap = await decode(file);
        if (cancelled) return;
        setOriginal({ width: bitmap.width, height: bitmap.height });
        const { size, format, quality, suffix } = plan(bitmap);
        const blob = await render(bitmap, size, format, quality);
        if (cancelled) return;
        setResult((previous) => {
          if (previous) URL.revokeObjectURL(previous.url);
          return { blob, url: URL.createObjectURL(blob), ...size, name: renamed(file.name, format, suffix) };
        });
      } catch (caught) {
        if (!cancelled) {
          setResult(null);
          setError((caught as Error).message);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file, ...deps]);
  return { result, original, error };
}

function ResultPanel({ file, result, original }: { file: PickedFile; result: Result; original: { width: number; height: number } | null }) {
  const change = result.blob.size / file.size - 1;
  return (
    <div className="tool-image-result">
      <img src={result.url} alt={`Preview of ${result.name}`} className="tool-image-preview" />
      <div className="tool-image-facts">
        <dl className="tool-stats">
          <div>
            <dt>Before</dt>
            <dd>{humanSize(file.size)}</dd>
          </div>
          <div>
            <dt>After</dt>
            <dd>{humanSize(result.blob.size)}</dd>
          </div>
          <div>
            <dt>Change</dt>
            <dd>{change <= 0 ? `−${Math.round(-change * 100)}%` : `+${Math.round(change * 100)}%`}</dd>
          </div>
          <div>
            <dt>Size</dt>
            <dd>
              {result.width}×{result.height}
            </dd>
          </div>
        </dl>
        {original && (original.width !== result.width || original.height !== result.height) && (
          <p className="tool-footnote">
            Was {original.width}×{original.height}.
          </p>
        )}
        <div className="tool-run">
          <button type="button" className="btn" onClick={() => downloadBlob(result.blob, result.name)}>
            Download {result.name}
          </button>
        </div>
      </div>
    </div>
  );
}

export function CompressImage() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const savable = useSavableFormats();
  const [chosen, setFormat] = useState<ImageFormat | null>(null);
  const [quality, setQuality] = useState(75);
  const [maxWidth, setMaxWidth] = useState(0);
  const lossy = FORMATS.filter((f) => f.value !== "image/png" && (savable ?? []).includes(f.value));
  const format: ImageFormat = chosen ?? (savable?.includes("image/webp") ? "image/webp" : "image/jpeg");
  const file = savable ? files[0] : undefined;
  const { result, original, error } = useImageJob(
    file,
    (bitmap) => ({
      size: targetSize(bitmap, maxWidth > 0 && maxWidth < bitmap.width ? { width: maxWidth } : {}, true),
      format,
      quality: quality / 100,
      suffix: "-compressed",
    }),
    [format, quality, maxWidth],
  );
  return (
    <div className="tool-body">
      <FileDrop accept="image/*" files={files} onChange={setFiles} hint="JPG, PNG, WebP or GIF. The image stays on your device." />
      <Options>
        <Choice label="Save as" value={format} options={lossy} onChange={setFormat} />
        <NumberField label="Quality" value={quality} onChange={(v) => setQuality(Math.min(100, Math.max(1, v || 1)))} min={1} max={100} suffix="%" />
        <NumberField label="Max width (0 = keep)" value={maxWidth} onChange={(v) => setMaxWidth(Math.max(0, v || 0))} min={0} step={100} suffix="px" />
      </Options>
      {error && <Notice tone="error">{error}</Notice>}
      {file && result && <ResultPanel file={file} result={result} original={original} />}
      {file && result && result.blob.size >= file.size && (
        <Notice>This file is already well compressed — the new one is not smaller. Try a lower quality or a smaller width.</Notice>
      )}
    </div>
  );
}

export function ResizeImage() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  // null: not typed yet, so the image keeps its own size (no upscaling by default).
  const [width, setWidth] = useState<number | null>(null);
  const [height, setHeight] = useState(0);
  const [keepRatio, setKeepRatio] = useState(true);
  const file = files[0];
  const savable = useSavableFormats();
  const sourceFormat = useMemo<ImageFormat>(
    () =>
      file && (Object.keys(EXTENSION) as ImageFormat[]).includes(file.type as ImageFormat) && savable?.includes(file.type as ImageFormat)
        ? (file.type as ImageFormat)
        : "image/png",
    [file, savable],
  );
  const { result, original, error } = useImageJob(
    file,
    (bitmap) => ({
      size: resizeSize(bitmap, width, height, keepRatio),
      format: sourceFormat,
      quality: 0.92,
      suffix: "-resized",
    }),
    [width, height, keepRatio, sourceFormat],
  );
  return (
    <div className="tool-body">
      <FileDrop
        accept="image/*"
        files={files}
        onChange={(next) => {
          // A new image starts at its own size again.
          setFiles(next);
          setWidth(null);
          setHeight(0);
        }}
        hint="Saved in the same format it came in."
      />
      <Options>
        <NumberField
          label="Width (0 = auto)"
          // Untouched, it shows the image's own width; with only a height typed, 0 (auto).
          value={width ?? (height ? 0 : (original?.width ?? 0))}
          onChange={(v) => setWidth(Math.max(0, v || 0))}
          min={0}
          suffix="px"
        />
        <NumberField label="Height (0 = auto)" value={height} onChange={(v) => setHeight(Math.max(0, v || 0))} min={0} suffix="px" />
        <Check label="Keep proportions" checked={keepRatio} onChange={setKeepRatio} />
      </Options>
      {error && <Notice tone="error">{error}</Notice>}
      {file && result && <ResultPanel file={file} result={result} original={original} />}
    </div>
  );
}

export function ConvertImage() {
  const [files, setFiles] = useState<PickedFile[]>([]);
  const [format, setFormat] = useState<ImageFormat>("image/png");
  const savable = useSavableFormats();
  const targets = FORMATS.filter((f) => (savable ?? ["image/png", "image/jpeg"]).includes(f.value));
  const file = files[0];
  const { result, original, error } = useImageJob(
    file,
    (bitmap) => ({ size: { width: bitmap.width, height: bitmap.height }, format, quality: 0.92, suffix: "" }),
    [format],
  );
  return (
    <div className="tool-body">
      <FileDrop accept="image/*" files={files} onChange={setFiles} hint="Convert between JPG, PNG and WebP." />
      <Options>
        <Choice label="Convert to" value={format} options={targets} onChange={setFormat} />
      </Options>
      {savable && !savable.includes("image/webp") && (
        <Notice>This browser can open WebP images but cannot save them, so WebP is not offered here.</Notice>
      )}
      {format === "image/jpeg" && <Notice>JPG has no transparency; transparent areas become white.</Notice>}
      {error && <Notice tone="error">{error}</Notice>}
      {file && result && <ResultPanel file={file} result={result} original={original} />}
    </div>
  );
}
