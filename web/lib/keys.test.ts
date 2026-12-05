import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { KEY_PATTERN, displayPrefix, hashKey, keyFromBytes, newKey } from "./keys";

// The engine's vectors (src/papyrus/hosted/keys.py): the web side must make
// and hash keys exactly as the API checks them.
type Vector = { bytes_hex: string; key: string; sha256: string; prefix: string };
const VECTORS: Vector[] = JSON.parse(readFileSync(new URL("../../tests/hosted/key_vectors.json", import.meta.url), "utf8"));

const bytes = (hex: string) => Uint8Array.from(hex.match(/../g)!.map((pair) => parseInt(pair, 16)));

afterEach(() => vi.restoreAllMocks());

describe("the shared key vectors", () => {
  it("are all here", () => {
    expect(VECTORS).toHaveLength(3);
  });

  it.each(VECTORS)("$prefix: the key from its bytes, in base62", (vector) => {
    expect(keyFromBytes(bytes(vector.bytes_hex))).toBe(vector.key);
  });

  it.each(VECTORS)("$prefix: the sha256 hex the database stores", async (vector) => {
    expect(await hashKey(vector.key)).toBe(vector.sha256);
  });

  it.each(VECTORS)("$prefix: the display prefix", (vector) => {
    expect(displayPrefix(vector.key)).toBe(vector.prefix);
  });
});

describe("newKey", () => {
  it("is pap_live_ and 43 base62 characters", () => {
    for (let i = 0; i < 50; i++) expect(newKey()).toMatch(KEY_PATTERN);
    expect(KEY_PATTERN.source).toBe("^pap_live_[0-9A-Za-z]{43}$");
  });

  it("draws 32 bytes from Web Crypto", () => {
    const spy = vi.spyOn(globalThis.crypto, "getRandomValues");
    newKey();
    expect(spy).toHaveBeenCalledTimes(1);
    expect((spy.mock.calls[0][0] as Uint8Array).length).toBe(32);
  });

  it("is different every time", () => {
    expect(new Set(Array.from({ length: 100 }, newKey)).size).toBe(100);
  });
});

describe("keyFromBytes", () => {
  it("refuses anything but 32 bytes", () => {
    expect(() => keyFromBytes(new Uint8Array(31))).toThrow(/32/);
  });
});
