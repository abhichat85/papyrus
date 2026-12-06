import { SeverityNumber } from "@opentelemetry/api-logs";
import { after, NextRequest, NextResponse } from "next/server";
import { flushPostHogLogs, posthogLogger } from "@/instrumentation";
import { engineForm, relayHeaders } from "@/lib/server/convert-proxy";

/**
 * Proxy to the Papyrus engine.
 *
 * The web app never parses documents itself — there is exactly one
 * implementation of the pipeline, in Python, and this route hands the
 * upload to it. Keeping the engine behind the proxy also means the browser
 * never talks to it directly, so it can stay bound to localhost.
 */

const API = process.env.PAPYRUS_API_URL ?? "http://127.0.0.1:8787";

// Serverless platforms cap request bodies well below what the engine can
// handle — Vercel at 4.5 MB. Locally there is no such cap, so the limit is
// configuration rather than a constant, and the message names the real
// reason so nobody goes hunting in the engine for it.
const MAX_BYTES = Number(process.env.PAPYRUS_MAX_UPLOAD_BYTES ?? 25 * 1024 * 1024);
const LIMIT_LABEL = MAX_BYTES >= 1024 * 1024
  ? `${Math.round(MAX_BYTES / (1024 * 1024))} MB`
  : `${Math.round(MAX_BYTES / 1024)} KB`;

export const runtime = "nodejs";
export const maxDuration = 60;

/**
 * Headers for every engine call. When the engine is deployed with
 * PAPYRUS_API_KEY it refuses requests without the same key, so only this
 * proxy can reach it, and the proxy passes on who the visitor is so the
 * engine's per-visitor rate limit counts people rather than this server.
 */
function engineHeaders(request: NextRequest): HeadersInit {
  const headers: Record<string, string> = {};
  const key = process.env.PAPYRUS_ENGINE_KEY;
  if (key) headers["x-papyrus-key"] = key;
  const ip = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() || request.headers.get("x-real-ip");
  if (ip) headers["x-papyrus-client"] = ip;
  return headers;
}

// The two fallbacks below exist only for an engine older than the
// `include` option, which ignores it and returns the Markdown alone.
async function fetchChunks(file: File, chunkSize: string, headers: HeadersInit): Promise<unknown[]> {
  try {
    const form = new FormData();
    form.append("file", file, file.name);
    form.append("chunk_size", chunkSize);
    const response = await fetch(`${API}/v1/chunk`, { method: "POST", body: form, headers });
    return response.ok ? ((await response.json()).chunks ?? []) : [];
  } catch {
    return [];
  }
}

async function fetchComparison(file: File, headers: HeadersInit): Promise<Record<string, unknown>> {
  try {
    const form = new FormData();
    form.append("file", file, file.name);
    const response = await fetch(`${API}/v1/compare`, { method: "POST", body: form, headers });
    if (!response.ok) return {};
    const body = await response.json();
    return { baseline: body.baseline, headline: body.headline, recovered: body.recovered };
  } catch {
    return {};
  }
}

export async function POST(request: NextRequest) {
  const started = Date.now();
  let incoming: FormData;
  try {
    incoming = await request.formData();
  } catch {
    return NextResponse.json({ error: "Send the file as multipart/form-data.", code: "bad_request" }, { status: 400 });
  }

  const file = incoming.get("file");
  if (!(file instanceof File)) {
    return NextResponse.json({ error: "No file in the request.", code: "bad_request" }, { status: 400 });
  }
  if (file.size === 0) {
    return NextResponse.json({ error: "That file is empty.", code: "bad_request" }, { status: 400 });
  }
  if (file.size > MAX_BYTES) {
    return NextResponse.json(
      {
        error: `This demo accepts files up to ${LIMIT_LABEL}. Papyrus itself handles 50 MB — run it locally for anything larger.`,
        code: "file_too_large",
      },
      { status: 413 },
    );
  }

  const outgoing = engineForm(incoming, file);

  const headers = engineHeaders(request);
  const received = Date.now();

  try {
    const response = await fetch(`${API}/v1/convert`, { method: "POST", body: outgoing, headers });
    const answered = Date.now();
    const payload = await response.json();
    const relayed = relayHeaders(response);
    // One dedicated PostHog log per conversion: sizes and timings only, never names or content.
    posthogLogger?.emit({
      body: "conversion completed",
      severityNumber: response.ok ? SeverityNumber.INFO : SeverityNumber.ERROR,
      attributes: {
        event: "conversion.completed",
        outcome: response.ok ? "succeeded" : "failed",
        http_status_code: response.status,
        file_size_bytes: file.size,
        read_ms: received - started,
        engine_ms: answered - received,
        body_ms: Date.now() - answered,
      },
    });
    after(flushPostHogLogs);

    // Keep the existing local diagnostic output unchanged.
    console.log(
      JSON.stringify({
        convert: { bytes: file.size, status: response.status, read_ms: received - started, engine_ms: answered - received, body_ms: Date.now() - answered },
      }),
    );
    if (!response.ok) {
      return NextResponse.json(
        {
          error: payload.error ?? "Conversion failed.",
          code: payload.code ?? "error",
          ...(payload.request_id ?? relayed.get("x-request-id")
            ? { request_id: payload.request_id ?? relayed.get("x-request-id") }
            : {}),
        },
        { status: response.status, headers: relayed },
      );
    }

    // A current engine has already filled chunks and the comparison from
    // this one conversion. An older one has not; fetch them the old way.
    // Both are enrichments — a failure in either must never cost the user
    // their Markdown.
    if ("chunks" in payload && "recovered" in payload) {
      return NextResponse.json(payload, { headers: relayed });
    }
    const [chunks, comparison] = await Promise.all([
      fetchChunks(file, String(incoming.get("chunk_size") ?? 1200), headers),
      fetchComparison(file, headers),
    ]);

    return NextResponse.json({ ...payload, chunks, ...comparison }, { headers: relayed });
  } catch {
    posthogLogger?.emit({
      body: "conversion engine unavailable",
      severityNumber: SeverityNumber.ERROR,
      attributes: {
        event: "conversion.completed",
        outcome: "engine_unreachable",
        file_size_bytes: file.size,
        elapsed_ms: Date.now() - started,
      },
    });
    after(flushPostHogLogs);

    return NextResponse.json(
      {
        error: "The Papyrus engine is not reachable. Start it with `papyrus serve`.",
        code: "engine_unreachable",
      },
      { status: 503 },
    );
  }
}
