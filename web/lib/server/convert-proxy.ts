/**
 * Pieces of the convert proxy that are worth testing on their own: the form
 * sent to the engine and the headers passed back to the browser.
 */

/** Everything the site needs from one parse: the Markdown, plus these. */
const INCLUDE = "chunks,compare,ir,manifest";

/** Headers the browser needs to see from the engine, when it sent them. */
const RELAYED = ["retry-after", "x-request-id", "x-papyrus-pages"] as const;

export function engineForm(incoming: FormData, file: File): FormData {
  const outgoing = new FormData();
  outgoing.append("file", file, file.name);
  outgoing.append("chunk", "true");
  outgoing.append("chunk_size", String(incoming.get("chunk_size") ?? 1200));
  outgoing.append("images", "placeholder");
  outgoing.append("frontmatter", String(incoming.get("frontmatter") ?? "true"));
  outgoing.append("include", INCLUDE);
  return outgoing;
}

export function relayHeaders(engine: Response): Headers {
  const headers = new Headers();
  for (const name of RELAYED) {
    const value = engine.headers.get(name);
    if (value) headers.set(name, value);
  }
  return headers;
}
