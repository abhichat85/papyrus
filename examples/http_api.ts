// Convert a file through the Papyrus HTTP API.
//
//   papyrus serve --port 8787
//   PAPYRUS_API=http://127.0.0.1:8787 node --experimental-strip-types examples/http_api.ts report.pdf
//
// Node 22.6+ (fetch, FormData, Blob are built in). A hosted API needs the key
// in PAPYRUS_API_KEY; `papyrus serve` locally needs none.
import { readFile } from "node:fs/promises";
import { basename } from "node:path";

const base = (process.env.PAPYRUS_API ?? "http://127.0.0.1:8787").replace(/\/$/, "");
const file = process.argv[2];
if (!file) {
  console.error("usage: node --experimental-strip-types examples/http_api.ts FILE");
  process.exit(2);
}

const form = new FormData();
form.append("file", new Blob([await readFile(file)]), basename(file));

const headers: Record<string, string> = {};
if (process.env.PAPYRUS_API_KEY) headers["x-papyrus-key"] = process.env.PAPYRUS_API_KEY;

const response = await fetch(`${base}/v1/convert`, { method: "POST", body: form, headers });
if (!response.ok) {
  console.error(`HTTP ${response.status}: ${await response.text()}`);
  process.exit(1);
}

const result = (await response.json()) as { title: string | null; markdown: string };
console.log(`title: ${result.title ?? "(none)"}`);
console.log(`x-request-id: ${response.headers.get("x-request-id")}`);
console.log(`markdown: ${result.markdown.length} characters`);
