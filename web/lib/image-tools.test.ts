import { describe, expect, it } from "vitest";
import { renamed, resizeSize, targetSize } from "./image-tools";

describe("targetSize", () => {
  const photo = { width: 4000, height: 3000 };

  it("follows the original shape from one side", () => {
    expect(targetSize(photo, { width: 1000 }, true)).toEqual({ width: 1000, height: 750 });
    expect(targetSize(photo, { height: 300 }, true)).toEqual({ width: 400, height: 300 });
  });

  it("fits inside a box without distorting", () => {
    expect(targetSize(photo, { width: 1000, height: 1000 }, true)).toEqual({ width: 1000, height: 750 });
  });

  it("stretches only when asked to", () => {
    expect(targetSize(photo, { width: 1000, height: 1000 }, false)).toEqual({ width: 1000, height: 1000 });
  });

  it("keeps the original when nothing is given, and clamps extremes", () => {
    expect(targetSize(photo, {}, true)).toEqual(photo);
    expect(targetSize(photo, { width: 99999 }, false).width).toBe(16384);
  });
});

it("reads sides that are getters, as on an ImageBitmap", () => {
  class Bitmap {
    get width() {
      return 640;
    }
    get height() {
      return 480;
    }
  }
  expect(targetSize(new Bitmap(), {}, true)).toEqual({ width: 640, height: 480 });
});

describe("resizeSize (the resize tool's default)", () => {
  const small = { width: 640, height: 480 };

  it("keeps the image's own size until a size is typed, so nothing is upscaled by default", () => {
    expect(resizeSize(small, null, 0, true)).toEqual(small);
    expect(resizeSize({ width: 4000, height: 3000 }, null, 0, true)).toEqual({ width: 4000, height: 3000 });
  });

  it("follows what the visitor typed, larger included", () => {
    expect(resizeSize(small, 320, 0, true)).toEqual({ width: 320, height: 240 });
    expect(resizeSize(small, 1280, 0, true)).toEqual({ width: 1280, height: 960 });
    expect(resizeSize(small, null, 240, true)).toEqual({ width: 320, height: 240 });
    expect(resizeSize(small, 0, 0, true)).toEqual(small);
  });
});

describe("renamed", () => {
  it("swaps the extension and adds a suffix", () => {
    expect(renamed("holiday.photo.HEIC", "image/jpeg", "-small")).toBe("holiday.photo-small.jpg");
  });
});
