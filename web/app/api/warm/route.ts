import { NextResponse } from "next/server";

/**
 * Wakes the engine. The hosted engine scales to zero, so the first
 * conversion after a quiet spell waits for it to start; the converter calls
 * this once when it appears, and the engine is up by the time a file is
 * dropped. /v1/health is public, so no key is involved, and it converts
 * nothing, so it counts toward no limit. Nothing is read from the visitor.
 */

const API = process.env.PAPYRUS_API_URL ?? "http://127.0.0.1:8787";

export const runtime = "nodejs";
export const maxDuration = 60;

export async function GET() {
  try {
    const response = await fetch(`${API}/v1/health`, { cache: "no-store", signal: AbortSignal.timeout(55_000) });
    return NextResponse.json({ ok: response.ok }, { headers: { "cache-control": "no-store" } });
  } catch {
    return NextResponse.json({ ok: false }, { headers: { "cache-control": "no-store" } });
  }
}
