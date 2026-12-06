/** Image sizing for the free image tools; the pixels are handled by the browser's canvas. */

export type ImageFormat = "image/jpeg" | "image/png" | "image/webp";

export const FORMAT_LABEL: Record<ImageFormat, string> = {
  "image/jpeg": "JPG",
  "image/png": "PNG",
  "image/webp": "WebP",
};

export const EXTENSION: Record<ImageFormat, string> = {
  "image/jpeg": "jpg",
  "image/png": "png",
  "image/webp": "webp",
};

/**
 * Target dimensions. Give a width, a height, or both; with `keepRatio`
 * the missing side (or the overshooting side) follows the original shape.
 * Never returns less than 1×1 or more than 16384 on a side.
 */
export function targetSize(
  original: { width: number; height: number },
  wanted: { width?: number; height?: number },
  keepRatio: boolean,
): { width: number; height: number } {
  const ratio = original.width / original.height;
  let width = wanted.width && wanted.width > 0 ? wanted.width : undefined;
  let height = wanted.height && wanted.height > 0 ? wanted.height : undefined;
  // Read the sides explicitly: an ImageBitmap's width and height are
  // getters, so spreading it would copy nothing and draw a 0×0 canvas.
  if (!width && !height) return { width: original.width, height: original.height };
  if (keepRatio) {
    if (width && height) {
      // Fit inside the box without distorting.
      const scale = Math.min(width / original.width, height / original.height);
      width = original.width * scale;
      height = original.height * scale;
    } else if (width) {
      height = width / ratio;
    } else if (height) {
      width = height * ratio;
    }
  }
  const clamp = (n: number) => Math.min(16384, Math.max(1, Math.round(n)));
  return { width: clamp(width ?? original.width), height: clamp(height ?? original.height) };
}

/**
 * The resize tool's output size. Until the visitor types a width (`null`
 * means untouched) or a height, it is the image's own size: a small image is
 * never upscaled by a default. 0 in either field means "follow the other".
 */
export function resizeSize(
  original: { width: number; height: number },
  width: number | null,
  height: number,
  keepRatio: boolean,
): { width: number; height: number } {
  return targetSize(original, { width: width ?? undefined, height: height || undefined }, keepRatio);
}

export function renamed(name: string, format: ImageFormat, suffix = ""): string {
  const stem = name.replace(/\.[^.]+$/, "") || "image";
  return `${stem}${suffix}.${EXTENSION[format]}`;
}
