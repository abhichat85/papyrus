# Papyrus Free Tools Site Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the deployed Papyrus demo into a free, no-signup "make any file AI-ready" site for everyday AI users, with a URL trick, 35–50 browser tools and sponsor slots, live in 3 days.

**Architecture:** The engine stays a Vercel Python function (`api/index.py`), now locked behind a shared secret. The Next.js app (`web/`) is the only public surface: it rate-limits per IP, calls the engine once per drop via `/v1/compare`, fetches public URLs safely for the URL trick, and serves browser-only tools from a registry. No database; the URL-trick cache is the Vercel CDN.

**Tech Stack:** Python 3.11+ / FastAPI (existing engine), Next.js 16 + React 19 (existing web), vitest, pytest, `undici` (safe fetch), `@upstash/ratelimit` + `@upstash/redis`, `posthog-js` + `posthog-node` (cookieless), `gpt-tokenizer`, `pdf-lib`, `heic2any`, `turndown`, `papaparse`, `xlsx` (SheetJS, Excel → CSV).

**Spec:** `docs/superpowers/specs/2026-12-04-papyrus-free-tools-site-design.md`

## Global Constraints

- Parsers never emit Markdown; renderers never parse files. Nothing under `src/papyrus/` changes except where a task names it (spec §5).
- No LLM call anywhere (spec §4).
- Upload and URL-fetch cap: 20 MiB (`20 * 1024 * 1024`), engine and web alike (spec §7).
- Uploaded files are never written to storage; the only cache is the 24-hour CDN cache of URL-trick results (spec §7).
- Never claim "nothing leaves your device" about the converter. Converter badge: **"Converted on our server, never stored"**. Browser tools badge: **"Runs in your browser"** (spec §3.3, §5).
- The before/after card never says "what ChatGPT sees" (spec §3.1).
- No invented numbers: the tool count on the page is `TOOLS.length`; no user counts until real (spec §5).
- Every listed tool works; nothing "coming soon" (spec §3.3).
- Analytics are cookieless; no-op when keys are unset (spec §3.6).
- Builder-facing words (RAG, chunks, MCP, IR) never appear above the fold (spec §2).
- Budget ₹10,000 including domain (spec §7).
- Design language: keep Newsreader / Bricolage Grotesque / JetBrains Mono and the existing colours (cinnabar for recovered structure, lapis for machine surfaces); consumer-friendly layout (big drop zone, plain words, tool grid) (spec §7).
- Brand name and base URL come only from `web/lib/site.ts` (Task 8); never hard-code "Papyrus" or a domain in copy elsewhere (spec §11).
- Definition of done from `AGENTS.md` applies: `pytest`, `ruff check src tests scripts api`, `ruff format --check src tests scripts api`, and in `web/`: `npx tsc --noEmit`, `npm test`, `npm run build`.

## Review Focus

1. **A 15–20 MiB slide deck from a phone** — expected: converts, or a plain "over 20 MB" message; never a bare platform 413. Pinned in Task 3 (`rejects files over 20 MiB with file_too_large`) and Task 15 (prod smoke test with a 15 MiB file).
2. **A URL that redirects to an internal address** (e.g. a public URL 302 → `http://169.254.169.254/`) — expected: refused, nothing fetched. Pinned in Task 5 (`refuses a redirect to a private address`).
3. **A URL-trick link opened inside the X in-app browser, with `https://` collapsed to `https:/`** — expected: the page converts the right document. Pinned in Task 5 (`parseTargetUrl` cases) and Task 16 (manual check in the X app).
4. **The same viral URL hit 10,000 times** — expected: one conversion, then CDN hits; errors are never cached. Pinned in Task 6 (`success responses carry s-maxage=86400`, `errors carry no-store`).
5. **A scanned (image-only) PDF** — expected: a plain message that the file has no extractable text (OCR is off), not an empty result that looks like a bug. Pinned in Task 4 (`shows the no-text message when markdown body is empty`).

---

### Task 1: Lock the engine behind a shared secret

**Files:**
- Modify: `api/index.py`
- Test: `tests/test_vercel_shim.py` (new)

**Interfaces:**
- Produces: engine requires header `x-papyrus-key: <PAPYRUS_ENGINE_SECRET>` on every request except `GET /` and `GET /healthz`, **only when** `PAPYRUS_ENGINE_SECRET` is set. Unset → open (local dev, Docker, CLI users). 401 body: `{"error": "This engine only accepts requests from the Papyrus site.", "code": "unauthorized"}`.
- Produces: default `PAPYRUS_MAX_FILE_BYTES` in the shim becomes `20 * 1024 * 1024`.

- [ ] **Step 1: Create the branch**

```bash
git checkout -b feat/free-tools-site
git add docs/superpowers/specs/2026-12-04-papyrus-free-tools-site-design.md docs/superpowers/plans/2026-12-04-papyrus-free-tools-site.md
git commit -m "docs: free tools site design and plan"
```

- [ ] **Step 2: Write the failing tests** in `tests/test_vercel_shim.py`. Load `api/index.py` with `importlib.util.spec_from_file_location` once (module scope); toggle the secret per test with `monkeypatch.setenv` / `delenv` (the middleware reads the env per request).

```python
def test_open_when_no_secret(client, monkeypatch):
    monkeypatch.delenv("PAPYRUS_ENGINE_SECRET", raising=False)
    assert client.get("/v1/formats").status_code == 200

def test_rejects_missing_key(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_ENGINE_SECRET", "s3cret")
    r = client.get("/v1/formats")
    assert r.status_code == 401 and r.json()["code"] == "unauthorized"

def test_rejects_wrong_key(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_ENGINE_SECRET", "s3cret")
    assert client.get("/v1/formats", headers={"x-papyrus-key": "nope"}).status_code == 401

def test_accepts_right_key(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_ENGINE_SECRET", "s3cret")
    assert client.get("/v1/formats", headers={"x-papyrus-key": "s3cret"}).status_code == 200

def test_health_and_index_stay_open(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_ENGINE_SECRET", "s3cret")
    assert client.get("/healthz").status_code == 200
    assert client.get("/").status_code == 200

def test_shim_default_limit_is_20_mib():
    assert os.environ["PAPYRUS_MAX_FILE_BYTES"] == str(20 * 1024 * 1024)
```

The last test must run in a process where `PAPYRUS_MAX_FILE_BYTES` was not set before the shim imported; guard with `pytest.mark.skipif` if the env pre-existed.

- [ ] **Step 3: Run** `pytest tests/test_vercel_shim.py -v` — Expected: FAIL (no auth, limit is 4 MiB).

- [ ] **Step 4: Implement** in `api/index.py`: raise the default to `20 * 1024 * 1024` and update the docstring (Vercel's large-body beta, `VERCEL_SUPPORT_LARGE_REQUEST_BODY=1`, allows 20 MiB). Add an `@app.middleware("http")` that reads `os.environ.get("PAPYRUS_ENGINE_SECRET")` per request and compares with `hmac.compare_digest`. Let `OPTIONS` through untouched (CORS preflight). Keep the change in the shim; do not touch `src/papyrus/api/main.py`.

- [ ] **Step 5: Run** `pytest -q && ruff check src tests scripts api && ruff format --check src tests scripts api` — Expected: all pass.

- [ ] **Step 6: Commit** `git commit -am "feat(api): lock the hosted engine behind a shared secret, 20 MiB uploads"` (add the new test file first).

---

### Task 2: Web foundations — engine client, rate limit, analytics, test config

**Files:**
- Create: `web/vitest.config.ts`, `web/lib/engine.ts`, `web/lib/ratelimit.ts`, `web/lib/analytics.ts`, `web/lib/analytics-server.ts`, `web/components/Analytics.tsx`
- Test: `web/lib/engine.test.ts`, `web/lib/ratelimit.test.ts`
- Modify: `web/package.json` (deps), `web/app/layout.tsx` (mount `<Analytics />`), `web/app/api/formats/route.ts` (use `engineFetch`)

**Interfaces:**
- Produces: `engineFetch(path: string, init?: RequestInit): Promise<Response>` — prefixes `process.env.PAPYRUS_API_URL ?? "http://127.0.0.1:8787"`, adds `x-papyrus-key` when `PAPYRUS_ENGINE_SECRET` is set.
- Produces: `clientIp(headers: Headers): string` — first entry of `x-forwarded-for`, else `x-real-ip`, else `"unknown"`.
- Produces: `checkLimit(bucket: "convert" | "url", ip: string): Promise<{ ok: boolean; retryAfterSeconds: number }>` — sliding window **20 requests per 10 minutes per IP per bucket**. Upstash when `UPSTASH_REDIS_REST_URL` and `UPSTASH_REDIS_REST_TOKEN` are set; otherwise an in-memory map (per instance; dev and tests).
- Produces: `track(event: AnalyticsEvent, props?: Record<string, string | number>): void` (client) and `trackServer(event, props)` (server, `posthog-node`), both no-ops without `NEXT_PUBLIC_POSTHOG_KEY` / `POSTHOG_KEY`. `type AnalyticsEvent = "file_converted" | "url_converted" | "copied_for_ai" | "share_created" | "tool_used" | "sponsor_clicked"`.
- Produces: `UPLOAD_LIMIT_BYTES = Number(process.env.PAPYRUS_MAX_UPLOAD_BYTES ?? 20 * 1024 * 1024)` exported from `web/lib/engine.ts`; every route uses it instead of its own constant.

- [ ] **Step 1: Add deps and test config.** `npm --prefix web i @upstash/ratelimit @upstash/redis posthog-js posthog-node undici`. `vitest.config.ts` resolves `@` to the `web/` root and uses the `node` environment.

- [ ] **Step 2: Write failing tests.**

```ts
// ratelimit.test.ts (in-memory path: Upstash env unset)
it("allows 20 requests then blocks the 21st with a retry time", async () => {
  for (let i = 0; i < 20; i++) expect((await checkLimit("convert", "1.2.3.4")).ok).toBe(true);
  const r = await checkLimit("convert", "1.2.3.4");
  expect(r.ok).toBe(false);
  expect(r.retryAfterSeconds).toBeGreaterThan(0);
});
it("keeps buckets and IPs independent", async () => { /* 20× convert for A; url for A ok; convert for B ok */ });
it("clientIp takes the first x-forwarded-for entry", () => {
  expect(clientIp(new Headers({ "x-forwarded-for": "9.9.9.9, 10.0.0.1" }))).toBe("9.9.9.9");
  expect(clientIp(new Headers())).toBe("unknown");
});

// engine.test.ts (stub global fetch)
it("sends x-papyrus-key when the secret is set", async () => { /* expect header === "s3cret" */ });
it("omits the header when the secret is unset", async () => { /* expect no header */ });
```

- [ ] **Step 3: Run** `npm --prefix web test` — Expected: FAIL (modules missing).

- [ ] **Step 4: Implement** the four lib modules and `<Analytics />` (client component; `posthog.init(key, { api_host: process.env.NEXT_PUBLIC_POSTHOG_HOST ?? "https://us.i.posthog.com", persistence: "memory", autocapture: false, capture_pageview: true })`). Switch `formats/route.ts` to `engineFetch` and `UPLOAD_LIMIT_BYTES`.

- [ ] **Step 5: Run** `npm --prefix web test && npx --prefix web tsc --noEmit -p web` — Expected: PASS.

- [ ] **Step 6: Commit** `feat(web): engine client, per-IP rate limit, cookieless analytics`.

---

### Task 3: One conversion per drop, lazy chunks, 20 MiB

**Files:**
- Create: `web/lib/convert.ts`, `web/app/api/chunks/route.ts`
- Modify: `web/app/api/convert/route.ts` (becomes a thin wrapper)
- Test: `web/lib/convert.test.ts`

**Interfaces:**
- Consumes: `engineFetch`, `checkLimit`, `clientIp`, `UPLOAD_LIMIT_BYTES` (Task 2).
- Produces: `convertUpload(file: File, engine: typeof engineFetch): Promise<{ status: number; body: ConvertBody }>` where `ConvertBody` is the engine's `CompareResponse` (`filename, format, title, baseline, markdown, recovered, headline, warnings, duration_ms`) or `{ error: string; code: string }`. It calls **only** `POST /v1/compare`.
- Produces: `POST /api/chunks` (multipart `file`, `chunk_size`) → engine `/v1/chunk`, rate-limited in the `convert` bucket. Called by the UI only when the Chunks tab opens.
- Error codes the UI relies on: `file_too_large` (413), `rate_limited` (429, with `retry_after`), `engine_unreachable` (503), `bad_request` (400).

- [ ] **Step 1: Write failing tests** in `convert.test.ts` with a stub `engine`:

```ts
it("calls the engine exactly once, on /v1/compare", async () => { /* stub records paths; expect ["/v1/compare"] */ });
it("rejects files over 20 MiB with file_too_large", async () => {
  const big = new File([new Uint8Array(20 * 1024 * 1024 + 1)], "deck.pptx");
  expect((await convertUpload(big, stub)).body).toMatchObject({ code: "file_too_large" });
});
it("rejects an empty file with bad_request", async () => { /* ... */ });
it("maps a network failure to engine_unreachable", async () => { /* stub throws */ });
it("passes engine errors through with their status", async () => { /* stub 422 {error, code:"parse_error"} */ });
```

The 413 message: `"Files up to 20 MB work here. For bigger files, run Papyrus on your own machine."` (derive "20 MB" from `UPLOAD_LIMIT_BYTES`).

- [ ] **Step 2: Run** `npm --prefix web test -- convert` — Expected: FAIL.

- [ ] **Step 3: Implement** `convertUpload`; make `convert/route.ts` do: parse form → `checkLimit("convert", clientIp(req.headers))` → 429 `{ error: "Too many conversions — try again in a few minutes.", code: "rate_limited", retry_after }` → `convertUpload` → JSON. Delete `fetchChunks`/`fetchComparison`. Add `chunks/route.ts`.

- [ ] **Step 4: Run** `npm --prefix web test` — Expected: PASS.

- [ ] **Step 5: Commit** `perf(web): one engine conversion per drop; chunks on demand`.

---

### Task 4: Hero for everyday users

**Files:**
- Create: `web/components/ResultView.tsx` (extracted from `Converter.tsx`), `web/lib/token-fit.ts`, `web/lib/labels.ts`
- Modify: `web/components/Converter.tsx`, `web/app/page.tsx` (hero only), `web/app/s/[token]/page.tsx`, `web/app/s/[token]/opengraph-image.tsx`, `web/app/opengraph-image.tsx`, `web/lib/share.ts` (if it hard-codes labels)
- Test: `web/lib/token-fit.test.ts`, `web/components/ResultView.test.tsx` (add `@testing-library/react` + `jsdom`, per-file `// @vitest-environment jsdom`)

**Interfaces:**
- Consumes: `/api/convert` body from Task 3; `/api/chunks`; `track` (Task 2).
- Produces: `<ResultView result={ConvertBody} sourceLabel={string} onOpenChunks={() => Promise<Chunk[]>} />` — reused by the URL page in Task 7.
- Produces: `countTokens(text: string): number` (gpt-tokenizer, `o200k_base`) and `fitLabel(tokens: number): string`.
- Produces: `BASELINE_LABEL: "plain copy-paste" | "plain text extraction"` in `labels.ts` — the single source for every before/after label.

`fitLabel` thresholds and copy (model-agnostic on purpose — no context-window claims that can go stale):

| Tokens | Label |
|---|---|
| ≤ 8,000 | `short — fits any AI chat` |
| ≤ 100,000 | `medium — fits most AI chats` |
| ≤ 1,000,000 | `long — needs a large-context model` |
| > 1,000,000 | `too long for one chat — split it` (links to the text splitter tool) |

- [ ] **Step 1: Decide `BASELINE_LABEL`.** Run the web app against a local engine, drop each file in `web/public/samples/`, then copy-paste the same file from macOS Preview (PDF) and Word/Pages (DOCX, PPTX, XLSX) into a plain text box. If the pasted text matches the baseline pane's content for all four, set `"plain copy-paste"`; otherwise `"plain text extraction"`. Record the result in the commit message.

- [ ] **Step 2: Write failing tests.**

```ts
it("fitLabel boundaries", () => {
  expect(fitLabel(8000)).toBe("short — fits any AI chat");
  expect(fitLabel(8001)).toBe("medium — fits most AI chats");
  expect(fitLabel(100001)).toBe("long — needs a large-context model");
  expect(fitLabel(1000001)).toBe("too long for one chat — split it");
});
it("countTokens is non-zero for text and zero for empty", () => { /* ... */ });
// ResultView.test.tsx
it("primary button reads 'Copy for ChatGPT / Claude' and copies markdown", async () => { /* mock clipboard */ });
it("labels the before pane with BASELINE_LABEL, never 'ChatGPT sees'", () => { /* query text */ });
it("shows the no-text message when markdown body is empty", () => {
  // markdown that is only frontmatter + page anchors → "No text found. This looks like a scanned document; Papyrus doesn't read scans (no OCR) yet."
});
```

- [ ] **Step 3: Run** `npm --prefix web test` — Expected: FAIL.

- [ ] **Step 4: Implement.** Move the result panes out of `Converter.tsx` into `ResultView`. Primary button **Copy for ChatGPT / Claude** (fires `copied_for_ai`); secondary Download `.md`; token line `"~{n} tokens — {fitLabel}"`; views: Markdown (default), Before/after, Chunks (lazy via `onOpenChunks`). Drop the fields `/v1/compare` doesn't return (`sha256`, `word_count`, `block_count`, `detected_via`) or compute what's still shown on the client. `Converter` fires `file_converted` with `format` and a size bucket (`<1MB`, `1–5MB`, `5–20MB`); the share action fires `share_created`. Hero in `page.tsx`: H1 **"Make any file AI-ready"**, a one-line subhead in plain words naming PDF, Word, PowerPoint and Excel, the badge **"Converted on our server, never stored"**, and sample buttons kept. Share page and OG images: before side labelled with `BASELINE_LABEL`, after side "Papyrus".

- [ ] **Step 5: Run** web tests, `tsc`, `npm run build` — Expected: PASS. Run the dev server, drop each sample, and look at desktop and a 375 px viewport.

- [ ] **Step 6: Commit** `feat(web): everyday-user hero — copy for ChatGPT, token fit, honest before/after (label: <chosen>)`.

---

### Task 5: Safe fetch and target-URL parsing

**Files:**
- Create: `web/lib/target-url.ts`, `web/lib/safe-fetch.ts`
- Test: `web/lib/target-url.test.ts`, `web/lib/safe-fetch.test.ts`

**Interfaces:**
- Produces: `parseTargetUrl(pathname: string, search: string): URL | null`.
- Produces: `isPrivateAddress(ip: string): boolean`.
- Produces: `safeFetch(url: URL, opts?: { maxBytes?: number; timeoutMs?: number; maxRedirects?: number }): Promise<{ bytes: Uint8Array; contentType: string; finalUrl: string; filename: string }>`. Defaults: `UPLOAD_LIMIT_BYTES`, `15000`, `3`. Throws `FetchRefused` with `code: "scheme" | "private_address" | "too_many_redirects" | "too_large" | "timeout" | "content_type" | "http_status" | "dns"` and a plain-English `message`.

Rules for `parseTargetUrl`:
- Strip the leading `/`. Accept `https://x`, `https:/x` (collapsed), `http://x`, `http:/x`, and bare `host.tld/...` (gets `https://`).
- A bare first segment must contain a dot and a valid TLD-ish suffix, or return `null` (so `/foo` 404s).
- Reserved query param: `format` only; it is removed. Every other param stays on the target URL.
- Only `http:` / `https:`; anything else → `null`.

Rules for `safeFetch`:
- Connect through an `undici.Agent` whose `connect.lookup` resolves with `dns.lookup(host, { all: true })` and fails with `private_address` if **any** result `isPrivateAddress`. Checking at connect time closes the DNS-rebinding gap.
- Literal-IP hosts are checked directly.
- `redirect: "manual"`; follow up to 3, re-validating scheme and host each hop.
- Stream the body and abort past `maxBytes` (`too_large`); `AbortSignal.timeout(timeoutMs)` (`timeout`).
- Allowed content types (prefix match, ignoring parameters): `application/pdf`, `application/vnd.openxmlformats-officedocument.`, `application/epub+zip`, `text/csv`, `text/html`, `text/plain`, `text/markdown`, `application/octet-stream`. Anything else → `content_type`.
- No cookies or auth headers. User-Agent: `PapyrusBot/0.1 (+https://<site>/about-fetching)`, using the base URL from config.
- `filename`: from `Content-Disposition`, else the last path segment, else `document` plus an extension inferred from the content type.

- [ ] **Step 1: Write failing tests.**

```ts
// target-url.test.ts
it.each([
  ["/https://arxiv.org/pdf/1706.03762", "", "https://arxiv.org/pdf/1706.03762"],
  ["/https:/arxiv.org/pdf/1706.03762", "", "https://arxiv.org/pdf/1706.03762"],
  ["/arxiv.org/pdf/1706.03762", "", "https://arxiv.org/pdf/1706.03762"],
  ["/http:/example.com/a.pdf", "?dl=1&format=md", "http://example.com/a.pdf?dl=1"],
])("parses %s%s", (p, s, want) => expect(parseTargetUrl(p, s)?.toString()).toBe(want));
it.each(["/foo", "/tools", "/ftp:/x.com/a", "/javascript:alert(1)", "/"])("rejects %s", (p) =>
  expect(parseTargetUrl(p, "")).toBeNull());

// safe-fetch.test.ts
it.each(["127.0.0.1","10.1.2.3","172.16.0.1","192.168.1.1","169.254.169.254","0.0.0.0",
         "100.64.0.1","::1","fc00::1","fe80::1","::ffff:127.0.0.1"])("%s is private", (ip) =>
  expect(isPrivateAddress(ip)).toBe(true));
it.each(["8.8.8.8","1.1.1.1","2606:4700:4700::1111"])("%s is public", (ip) =>
  expect(isPrivateAddress(ip)).toBe(false));
it("refuses a literal private host", async () => { /* http://127.0.0.1/x → private_address */ });
it("refuses a redirect to a private address", async () => {
  // local test server on a public-looking path is itself private, so inject the lookup:
  // safeFetch accepts an internal `lookup` override for tests; first hop resolves to 93.184.216.34
  // and returns 302 → http://169.254.169.254/latest; expect private_address
});
it("stops after 3 redirects", async () => { /* too_many_redirects */ });
it("aborts past maxBytes", async () => { /* too_large */ });
it("rejects image/png", async () => { /* content_type */ });
```

The redirect and size tests use a local `http.createServer` plus an injected `lookup` (an internal options field, not part of the public signature) so the test server's loopback address is treated as public for the first hop only.

- [ ] **Step 2: Run** `npm --prefix web test -- target-url safe-fetch` — Expected: FAIL.

- [ ] **Step 3: Implement** both modules to the rules above.

- [ ] **Step 4: Run** — Expected: PASS.

- [ ] **Step 5: Commit** `feat(web): safe public-URL fetch and URL-trick path parsing`.

---

### Task 6: `/api/url` — convert a public URL, cached at the CDN

**Files:**
- Create: `web/app/api/url/route.ts`, `web/lib/url-convert.ts`
- Test: `web/lib/url-convert.test.ts`

**Interfaces:**
- Consumes: `parseTargetUrl`-validated `URL`, `safeFetch` (Task 5); `engineFetch`, `checkLimit("url", …)`, `trackServer` (Task 2).
- Produces: `GET /api/url?u=<encoded absolute URL>[&format=md]`.
  - JSON (default): `ConvertBody` plus `{ source_url: string }`.
  - `format=md`: `text/markdown; charset=utf-8`, body = Papyrus markdown.
- Produces: `convertUrl(target: URL, deps: { fetch: typeof safeFetch; engine: typeof engineFetch }): Promise<{ status: number; body: ConvertBody | { error: string; code: string } }>`.

Headers:
- **Success:** `Cache-Control: public, s-maxage=86400, stale-while-revalidate=0`.
- **Any error:** `Cache-Control: no-store`.
- Markdown larger than **4 MB** (Vercel's response cap is 4.5 MB) → 413 `{ code: "result_too_large", error: "This document is too big to convert from a link. Download it and drop it in the converter instead." }`.
- Rate limit is checked before fetching. CDN hits never reach the function, which is intended.
- `trackServer("url_converted", { domain, format, mode: "page" | "md" })` fires on each function run (cache misses only; noted in a code comment).

- [ ] **Step 1: Write failing tests.**

```ts
it("success responses carry s-maxage=86400", async () => { /* via the route's header builder */ });
it("errors carry no-store", async () => { /* FetchRefused → no-store */ });
it("returns text/markdown for format=md", async () => { /* ... */ });
it("maps FetchRefused codes to 400/413/504 with the refusal message", async () => {
  // private_address/scheme/content_type/http_status/dns → 400, too_large → 413, timeout → 504
});
it("refuses results over 4 MB with result_too_large", async () => { /* ... */ });
```

Keep headers in a pure helper `cacheHeaders(ok: boolean): HeadersInit` so it is testable without `next/server`.

- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** `convertUrl` (fetch → `FormData` with the fetched bytes as `File(filename)` → engine `/v1/compare`) and the thin route.
- [ ] **Step 4: Run** — Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): /api/url converts public links, 24h CDN cache`.

---

### Task 7: The URL-trick page, raw-Markdown rewrite, generic link preview

**Files:**
- Create: `web/app/[...url]/page.tsx`, `web/components/UrlResult.tsx`, `web/app/api/og/route.tsx`, `web/proxy.ts`
- Test: `web/lib/raw-mode.test.ts` (pure decision helper), manual checks

**Interfaces:**
- Consumes: `parseTargetUrl` (Task 5), `/api/url` (Task 6), `<ResultView>` (Task 4), `track` (Task 2).
- Produces: `wantsRawMarkdown(search: URLSearchParams, accept: string | null): boolean` in `web/lib/raw-mode.ts` — true when `format=md` or `accept` includes `text/markdown`.

Behaviour:
- `web/proxy.ts` (Next 16's replacement for `middleware.ts`; if the installed Next still expects `middleware.ts`, use that name) runs only on paths not under `/api`, `/_next`, `/s`, `/tools` or static files. When `wantsRawMarkdown` is true and `parseTargetUrl` succeeds, it rewrites to `/api/url?u=<target>&format=md`.
- `[...url]/page.tsx`: server component. Reconstructs the path from params, calls `parseTargetUrl`, and `notFound()` on `null`. Metadata: `robots: { index: false, follow: false }`, title `"{filename} → AI-ready Markdown · Papyrus"`, OG image `/api/og?name=<filename>`. Renders `<UrlResult target=… />`.
- `UrlResult`: client component. Fetches `/api/url?u=…`, shows the source URL, renders `<ResultView sourceLabel="Public document — cached for 24 hours" />`. It does **not** fire `url_converted`; `/api/url` already does that server-side for both modes (Task 6), and firing it here too would double-count. The page footer note reads: "Public documents are cached for 24 hours; uploaded files are never stored."
- `/api/og`: `ImageResponse` showing `{name} → AI-ready Markdown` plus the wordmark. It never fetches or converts anything.
- Existing static routes take precedence over the catch-all; confirm `/`, `/s/<token>`, `/tools/<slug>`, `/robots.txt`, `/sitemap.xml` and `/samples/*` are unaffected.

- [ ] **Step 1: Write the failing test** for `wantsRawMarkdown` (`format=md` → true; `Accept: text/markdown, */*` → true; `Accept: text/html` → false).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** the page, `UrlResult`, the OG route and `proxy.ts`.
- [ ] **Step 4: Verify** with the dev server and local engine:
  - `curl -s "localhost:3473/https://arxiv.org/pdf/1706.03762?format=md" | head` → Markdown starting with frontmatter.
  - `curl -sH "Accept: text/markdown" localhost:3473/arxiv.org/pdf/1706.03762 | head` → same.
  - Opening `localhost:3473/https://arxiv.org/pdf/1706.03762` in a browser renders the result.
  - `curl -s localhost:3473/foo -o /dev/null -w "%{http_code}"` → `404`.
  - `curl -s localhost:3473/http://127.0.0.1:8787/healthz?format=md` → refusal message.
- [ ] **Step 5: Run** web tests, `tsc`, `npm run build` — Expected: PASS.
- [ ] **Step 6: Commit** `feat(web): put the site in front of any link — page, raw Markdown, link preview`.

---

### Task 8: Tool registry, tool pages, homepage grid, sitemap

**Files:**
- Create: `web/lib/tools/registry.ts`, `web/app/tools/[slug]/page.tsx`, `web/components/ToolShell.tsx`, `web/components/ToolGrid.tsx`, `web/app/sitemap.ts`, `web/app/robots.ts`, `web/lib/site.ts`
- Test: `web/lib/tools/registry.test.ts`

**Interfaces:**
- Produces in `registry.ts`:

```ts
export type CategoryId = "ai" | "pdf" | "images" | "text" | "data" | "study";
export const CATEGORIES: { id: CategoryId; name: string; blurb: string }[];
export type Tool = {
  slug: string; name: string; category: CategoryId; description: string;
  runs: "browser" | "server";
  load: () => Promise<{ default: React.ComponentType }>;
};
export const TOOLS: Tool[];
export function toolBySlug(slug: string): Tool | undefined;
```

Category names: AI-ready, PDF, Images, Text, Data, Study & work.
- Produces in `site.ts`: `SITE_NAME = process.env.NEXT_PUBLIC_SITE_NAME ?? "Papyrus"`, `SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://papyrus-web.vercel.app"` — the only place brand and base URL live (spec §11).
- `ToolShell` renders the name, description, the badge from `runs`, the category's sponsor slot (Task 13 fills it), and the tool component. It fires `tool_used` with `slug` on first interaction.
- `/tools/[slug]`: `generateStaticParams` from `TOOLS`, per-tool metadata (title `"{name} — free, no signup · {SITE_NAME}"`, description, OG). `notFound()` for unknown slugs.
- The homepage grid groups by category and shows `"{TOOLS.length} free tools"`.
- The converter is a registry entry (`slug: "make-any-file-ai-ready"`, `runs: "server"`) whose page renders `<Converter />`.
- `sitemap.ts` lists `/` and every `/tools/<slug>`. `robots.ts` allows all, points to the sitemap, and disallows nothing (URL-trick pages carry `noindex` themselves).

- [ ] **Step 1: Write failing tests:**

```ts
it("slugs are unique and URL-safe", () => { /* /^[a-z0-9-]+$/ */ });
it("only the converter runs on the server", () => {
  expect(TOOLS.filter(t => t.runs === "server").map(t => t.slug)).toEqual(["make-any-file-ai-ready"]);
});
it("every tool loads a component", async () => { for (const t of TOOLS) expect((await t.load()).default).toBeTypeOf("function"); });
```

- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** with one placeholder-free tool to start (the converter) so the suite passes. Tasks 9–12 add the rest.
- [ ] **Step 4: Run** tests and build — Expected: PASS.
- [ ] **Step 5: Commit** `feat(web): tool registry, tool pages, grid, sitemap`.

---

### Tasks 9–12: The browser tools

Each of these four tasks follows the same pattern. Keep logic in `web/lib/tools/<area>.ts`, pure and unit-tested. Put UI in `web/components/tools/<slug>.tsx`, one component per tool and mobile-first. Add the registry entries. Each tool's UI needs: input (paste or file picker), output, Copy, and Download where it makes sense. Steps per task: write the logic tests → run (FAIL) → implement logic + components + registry entries → run tests and build (PASS) → open every new tool in the dev server at desktop and 375 px → commit.

The minimum set below adds up to **35 tools** including the converter. Add more only within the time box. Every tool must work (Global Constraints).

### Task 9: AI-ready and Text tools (14)

**Files:** `web/lib/tools/text.ts`, `web/lib/tools/text.test.ts`, `web/components/tools/*.tsx`, `web/lib/tools/registry.ts`
**Deps:** `turndown` (HTML → Markdown), `gpt-tokenizer` (reuse `countTokens`)

Category: the first seven rows are `ai`, the rest `text`.

| Slug | Logic function (in `text.ts`) | Tests must pin |
|---|---|---|
| `token-counter` | `countTokens` (Task 4) | count + `fitLabel` shown |
| `text-splitter` | `splitForContext(text: string, maxTokens: number): string[]` | never splits mid-paragraph unless a paragraph exceeds `maxTokens`; every part ≤ `maxTokens` |
| `clean-pdf-text` | `cleanPastedPdfText(text: string): string` | `"exam-\nple"` → `"example"`; single newlines inside a paragraph → spaces; blank lines kept |
| `markdown-table-builder` | `rowsToMarkdownTable(rows: string[][]): string` | pipes in cells escaped as `\|` |
| `markdown-preview` | (renderer only; no logic) | — |
| `html-to-markdown` | `htmlToMarkdown(html: string): string` | `<h2>` → `##`, `<table>` → GFM table |
| `markdown-to-plain-text` | `markdownToPlain(md: string): string` | headings, emphasis, links reduced to text |
| `word-counter` | `countText(text): { words, characters, charactersNoSpaces, sentences, paragraphs }` | multiple spaces and Unicode words |
| `case-converter` | `convertCase(text, mode: "upper"\|"lower"\|"title"\|"sentence")` | title case keeps short words lower except the first |
| `remove-duplicate-lines` | `dedupeLines(text, { caseSensitive: boolean })` | keeps first occurrence order |
| `sort-lines` | `sortLines(text, { order: "asc"\|"desc", numeric: boolean })` | numeric sort `2 < 10` |
| `find-and-replace` | `findReplace(text, find, replace, { regex, caseSensitive })` | invalid regex returns an error, not a throw |
| `text-diff` | `diffLines(a, b): { kind: "same"\|"add"\|"del"; line: string }[]` | simple LCS; added/removed lines marked |
| `remove-extra-whitespace` | `collapseWhitespace(text)` | trims lines, collapses runs of spaces, max one blank line |

Commit: `feat(tools): AI-ready and text tools`.

### Task 10: Data and Study & work tools (9)

**Files:** `web/lib/tools/data.ts`, `web/lib/tools/study.ts` (+ tests), components, registry
**Deps:** `papaparse`, `xlsx`

Category: the first five rows are `data`, the rest `study`.

| Slug | Logic function | Tests must pin |
|---|---|---|
| `csv-to-markdown-table` | `csvToMarkdown(csv: string): string` | quoted commas, header row |
| `csv-to-json` | `csvToJson(csv: string): string` / `jsonToCsv(json: string): string` | round trip on a 3×3 sample; invalid JSON → error message |
| `json-formatter` | `formatJson(text: string, indent: 2 \| 4): { ok: true; text } \| { ok: false; error; line? }` | reports the error position |
| `json-to-markdown-table` | `jsonArrayToMarkdown(text: string): string` | array of objects → union of keys as columns |
| `excel-to-csv` | `workbookToCsv(bytes: Uint8Array, sheet?: string): { sheets: string[]; csv: string }` | test with a workbook built by `xlsx` in the test |
| `citation-formatter` | `formatCitation(fields: CitationFields, style: "apa" \| "mla"): string` | one book + one web page per style, exact expected strings written in the test |
| `reading-time` | `readingTime(text: string, wpm = 238): { minutes: number; words: number }` | 476 words → 2 minutes |
| `percentage-calculator` | `percentage(obtained: number, total: number): number` and `gpa4(percent: number): number` (scale table in code: ≥ 93 → 4.0, ≥ 90 → 3.7, ≥ 87 → 3.3, ≥ 83 → 3.0, ≥ 80 → 2.7, ≥ 77 → 2.3, ≥ 73 → 2.0, ≥ 70 → 1.7, ≥ 67 → 1.3, ≥ 65 → 1.0, else 0) | the boundaries; UI labels it "a common US 4.0 scale — your school's may differ" |
| `pomodoro-timer` | `nextPhase(state): state` (25/5, long break 15 every 4) | phase sequence over 8 transitions |

Commit: `feat(tools): data and study tools`.

### Task 11: PDF tools (6)

**Files:** `web/lib/tools/pdf.ts` (+ test), components, registry
**Deps:** `pdf-lib`

| Slug | Logic function | Tests must pin |
|---|---|---|
| `merge-pdf` | `mergePdfs(files: Uint8Array[]): Promise<Uint8Array>` | page count = sum |
| `split-pdf` | `splitPdf(file, ranges: [number, number][]): Promise<Uint8Array[]>` | each output's page count |
| `extract-pdf-pages` | `extractPages(file, pages: number[]): Promise<Uint8Array>` | order preserved; out-of-range → error |
| `rotate-pdf` | `rotatePages(file, degrees: 90 \| 180 \| 270, pages?: number[])` | rotation read back |
| `reorder-pdf` | `reorderPages(file, order: number[])` | new order read back |
| `images-to-pdf` | `imagesToPdf(images: { bytes: Uint8Array; type: "image/png" \| "image/jpeg" }[]): Promise<Uint8Array>` | one page per image |

Tests build their input PDFs with `pdf-lib` in the test. Encrypted PDFs show the error "This PDF is password-protected" (test with an encrypted fixture if `pdf-lib` can create one; otherwise check manually and note it in the commit).

Commit: `feat(tools): PDF tools`.

### Task 12: Image tools (5)

**Files:** `web/lib/tools/image.ts` (pure helpers + tests), components, registry
**Deps:** `heic2any`

| Slug | Logic | Tests must pin |
|---|---|---|
| `compress-image` | canvas re-encode at a quality slider; `targetDimensions(w, h, maxEdge)` pure | aspect ratio kept |
| `resize-image` | canvas; same pure helper | exact output size for a given width with the lock on |
| `convert-image` | canvas → PNG/JPG/WebP | `outputName("photo.heic", "image/jpeg") === "photo.jpg"` |
| `crop-image` | canvas with a drag box; `clampCrop(rect, w, h)` pure | the crop rectangle stays inside the image |
| `heic-to-jpg` | `heic2any` (dynamic import) | manual check on a real iPhone photo |

The canvas code is browser-only. Unit-test the pure helpers; verify the rest by hand in the dev server with a 12 MP photo (no tab crash, output downloads).

With all tools in, add to `registry.test.ts`:

```ts
it("every category has at least one tool", () => {
  for (const c of CATEGORIES) expect(TOOLS.some(t => t.category === c.id)).toBe(true);
});
it("ships at least 35 tools", () => expect(TOOLS.length).toBeGreaterThanOrEqual(35));
```

Commit: `feat(tools): image tools`.

---

### Task 13: Sponsor slots

**Files:**
- Create: `web/lib/sponsors.ts`, `web/components/SponsorStrip.tsx`, `web/components/SponsorSlot.tsx`, `web/components/YourBrandTile.tsx`
- Test: `web/lib/sponsors.test.ts`
- Modify: `web/app/page.tsx` (strip), `web/components/ToolShell.tsx` (category slot)

**Interfaces:**
- Produces:

```ts
export type Sponsor = { id: string; name: string; logo: string; line: string; href: string; placement: "homepage" | CategoryId; until: string /* ISO date */ };
export const SPONSORS: Sponsor[]; // starts empty
export function activeSponsors(placement: Sponsor["placement"], now?: Date): Sponsor[]; // until >= now
export function withUtm(href: string, slot: string): string; // utm_source=papyrus&utm_medium=sponsor&utm_campaign=<slot>
export const SPONSOR_CONTACT = { x: process.env.NEXT_PUBLIC_SPONSOR_X_URL ?? "", email: process.env.NEXT_PUBLIC_SPONSOR_EMAIL ?? "" };
```

- With no active sponsor, the strip and slots render only the **"+ Your brand here"** tile. No fake logos.
- Every sponsor link uses `rel="sponsored noopener"`, opens in a new tab, and fires `sponsor_clicked` with `{ sponsor, slot }`.
- `withUtm` keeps existing query params and overwrites existing `utm_*` params.

- [ ] **Step 1: Write failing tests** for `activeSponsors` (expired filtered out, placement filter) and `withUtm` (keeps `?ref=x`, overwrites `utm_source`).
- [ ] **Step 2: Run** — Expected: FAIL.
- [ ] **Step 3: Implement** the module and components.
- [ ] **Step 4: Run** tests and build — Expected: PASS. Check the empty state on the homepage and on a tool page.
- [ ] **Step 5: Commit** `feat(web): sponsor strip, category slots, your-brand tile`.

---

### Task 14: Homepage order and builder section

**Files:**
- Modify: `web/app/page.tsx`, `web/app/globals.css`

Order, top to bottom:
1. Hero (Task 4)
2. The URL trick, in plain words: "Put `{SITE_URL host}/` in front of any PDF link", with a live example link to `/https://arxiv.org/pdf/1706.03762`
3. Tool grid (Task 8)
4. Sponsor strip (Task 13)
5. Privacy in plain words: what's converted on the server and never stored, what runs in the browser, and the 24-hour cache for public links
6. **For builders:** `#mcp` (trimmed), a `curl "{SITE_URL}/https://…?format=md"` example, `chunks.jsonl`, self-hosting (`docker compose up` / `papyrus serve`), GitHub link
7. FAQ (trimmed to everyday questions)

Cut `#why` and `#local`, or move them under the builder section, at the builder's discretion. No builder words above item 6 (Global Constraints). No hosted-API endpoint is advertised.

- [ ] **Step 1: Restructure** the page.
- [ ] **Step 2: Verify** `npm run build`. Read the page top to bottom at 375 px and 1440 px. Grep the rendered HTML above the builder section for `RAG|chunk|MCP|IR` → no matches.
- [ ] **Step 3: Commit** `feat(web): homepage for everyday users, builder section below`.

---

### Task 15: Deploy and operations

**Files:**
- Modify: `README.md` (demo links, URL trick, `?format=md`), `docs/ARCHITECTURE.md` (engine lock, URL fetch path)

Founder-only steps (accounts, money, external services). The executor prepares exact values and asks; it never creates accounts or changes billing itself:
- **F1.** Confirm the Vercel plan for team "Accord AI". Upgrade to Pro if it's on Hobby (spec §11). Set a spend cap in Vercel → Settings → Billing (amount within the ₹10k budget).
- **F2.** Create an Upstash Redis database (Vercel Marketplace, free tier, region nearest the functions) and connect it to `papyrus-web`.
- **F3.** Create a PostHog project and provide `NEXT_PUBLIC_POSTHOG_KEY` / `POSTHOG_KEY`.
- **F4.** Domain: buy one or keep `papyrus-web.vercel.app` (spec §11). Set `NEXT_PUBLIC_SITE_URL`.
- **F5.** Sponsor contact: X DM link and email for `NEXT_PUBLIC_SPONSOR_X_URL` / `NEXT_PUBLIC_SPONSOR_EMAIL`.

Executor steps:
- [ ] **Step 1: Generate the engine secret** (`openssl rand -hex 32`). Set `PAPYRUS_ENGINE_SECRET` on **both** projects (`vercel env add … production`), and set `VERCEL_SUPPORT_LARGE_REQUEST_BODY=1` on both. Set `PAPYRUS_API_URL=https://papyrus-engine.vercel.app` and `PAPYRUS_MAX_UPLOAD_BYTES=20971520` on `papyrus-web`.
- [ ] **Step 2: Link and deploy.** From the repo root: `vercel link --project papyrus-engine` then `vercel deploy --prod`. From `web/`: `vercel link --project papyrus-web` then `vercel deploy --prod`.
- [ ] **Step 3: Smoke-test production.**
  - `curl -s https://papyrus-engine.vercel.app/v1/formats -o /dev/null -w "%{http_code}"` → `401`
  - `curl -s https://papyrus-engine.vercel.app/healthz` → `{"status":"ok",…}`
  - Drop each sample on the live site → result renders
  - Drop a 15 MiB PPTX → converts, or a clean message; a 21 MiB file → the 20 MB message
  - `curl -sI "$SITE/https://arxiv.org/pdf/1706.03762?format=md"` twice → the second response shows a CDN cache `HIT`
  - 21 rapid conversions from one IP → the 21st is a 429 with the friendly message
- [ ] **Step 4: Update the README and ARCHITECTURE docs**, then commit `docs: hosted site, URL trick, engine lock`.

---

### Task 16: QA and launch assets

- [ ] **Step 1: Check every tool** on desktop Chrome, mobile Safari (iOS) and Android Chrome. Any tool that doesn't work is fixed or **removed from the registry** before launch.
- [ ] **Step 2: Check URL-trick links inside the X in-app browser** (iOS and Android). Post a link in a private/draft DM to yourself, open it in-app, and confirm the page converts. Include both the `https://` and the collapsed form.
- [ ] **Step 3: Check link previews**: paste the homepage, a tool page, a share link and a URL-trick link into X's composer → each shows its OG image.
- [ ] **Step 4: Make the launch assets** (saved under `web/public/launch/`, not linked from the site):
  - before/after screenshots for the four samples, labelled with `BASELINE_LABEL`
  - a ≤ 30 s screen recording of drop → copy → paste into ChatGPT
  - a ≤ 20 s recording of the URL trick on `arxiv.org/pdf/1706.03762`
- [ ] **Step 5: Run the full definition of done** (Global Constraints) and commit `chore: launch QA and assets`.
