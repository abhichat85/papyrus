/**
 * What the mocked /api/convert answers, built from the Task 3 golden (the
 * engine's real response for sample.docx) so the e2e suite exercises the
 * same body shape the browser gets in production.
 */
import type { Page, Route } from "@playwright/test";
import golden from "../../lib/__golden__/sample-docx.json";

/** A success body for `filename`: the golden response, renamed. */
export function okBody(filename: string) {
  const format = filename.split(".").pop() ?? "docx";
  return { ...golden.json, filename, format };
}

export const PASSWORD_ERROR = "This PDF is password-protected.";

export function refusedBody(requestId: string) {
  return { error: PASSWORD_ERROR, code: "parse_error", request_id: requestId };
}

/** A small file to upload. Its bytes never matter: the converter is mocked. */
export function upload(name: string) {
  const mimeType = name.endsWith(".pdf")
    ? "application/pdf"
    : "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  return { name, mimeType, buffer: Buffer.from(`${name} fixture bytes\n`) };
}

/** The name of the file in a multipart upload, read from its part header. */
function uploadedName(route: Route): string {
  const body = route.request().postDataBuffer()?.toString("latin1") ?? "";
  return /filename="([^"]+)"/.exec(body)?.[1] ?? "";
}

export type Answer = { status: number; body: object; headers?: Record<string, string> };

/**
 * Mock /api/convert: each upload, by file name, gets the next answer in its
 * script; the last answer repeats. Also pins /api/formats so the page never
 * waits on an engine. Returns how many requests each file made.
 */
export async function mockConvert(page: Page, script: Record<string, Answer[]>) {
  const calls: Record<string, number> = {};
  await page.route("**/api/formats", (route) =>
    route.fulfill({ json: { upload_limit_bytes: 25 * 1024 * 1024, upload_limit_label: "25 MB" } }),
  );
  await page.route("**/api/warm", (route) => route.fulfill({ json: { ok: true } }));
  await page.route("**/api/convert", async (route) => {
    const name = uploadedName(route);
    const answers = script[name];
    if (!answers) return route.fulfill({ status: 500, json: { error: `unscripted upload ${name}` } });
    const n = calls[name] ?? 0;
    calls[name] = n + 1;
    const answer = answers[Math.min(n, answers.length - 1)];
    await route.fulfill({ status: answer.status, json: answer.body, headers: answer.headers });
  });
  return calls;
}

/** The brief's mixed batch: a.pdf converts, b.pdf is refused, c.docx is rate-limited once. */
export const MIXED: Record<string, Answer[]> = {
  "a.pdf": [{ status: 200, body: okBody("a.pdf") }],
  "b.pdf": [{ status: 422, body: refusedBody("req-b-422") }],
  "c.docx": [
    { status: 429, body: { error: "Too many requests", code: "rate_limited" }, headers: { "retry-after": "1" } },
    { status: 200, body: okBody("c.docx") },
  ],
};
