/**
 * Papyrus Dev API keys, made exactly as the engine checks them
 * (src/papyrus/hosted/keys.py; tests/hosted/key_vectors.json pins both).
 *
 * A key is `pap_live_` and 32 random bytes in base62 (0-9A-Za-z, most
 * significant digit first), left-padded with `0` to 43 characters. The
 * database keeps only `hashKey(key)` and `displayPrefix(key)`; the key itself
 * is shown once and never stored or logged.
 */

export const PREFIX = "pap_live_";
const ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz";
const RANDOM_BYTES = 32;
const BODY_LENGTH = 43; // 62**43 > 2**256 > 62**42
const DISPLAY_PREFIX_LENGTH = 13;

export const KEY_PATTERN = /^pap_live_[0-9A-Za-z]{43}$/;

/** The key for 32 given bytes; `newKey` feeds it random ones. */
export function keyFromBytes(raw: Uint8Array): string {
  if (raw.length !== RANDOM_BYTES) throw new Error(`a key is made from ${RANDOM_BYTES} bytes, not ${raw.length}`);
  let n = 0n;
  for (const byte of raw) n = (n << 8n) | BigInt(byte);
  let digits = "";
  while (n > 0n) {
    digits = ALPHABET[Number(n % 62n)] + digits;
    n /= 62n;
  }
  return PREFIX + digits.padStart(BODY_LENGTH, "0");
}

/** A fresh key from Web Crypto. Show it once; store only its hash and prefix. */
export function newKey(): string {
  return keyFromBytes(crypto.getRandomValues(new Uint8Array(RANDOM_BYTES)));
}

/** sha256 hex of the UTF-8 key: the only form of the key the database holds. */
export async function hashKey(key: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(key));
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

/** The first 13 characters (`pap_live_` and 4), safe to show and to log. */
export function displayPrefix(key: string): string {
  return key.slice(0, DISPLAY_PREFIX_LENGTH);
}
