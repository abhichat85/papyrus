# Privacy evidence

Each statement on `/privacy` (web/app/privacy/page.tsx, text in
web/lib/privacy.ts), beside the code or setting that proves it. Line numbers
are for the commit that introduced this file; if a statement changes, change
the page, this table and `web/lib/privacy.test.ts` together.

| Statement on /privacy | Evidence |
| --- | --- |
| The Papyrus Cloud server reads an upload into memory and passes it on. | `web/app/api/convert/route.ts:73` (`request.formData()`), `:95` (`engineForm`), `:101` (`fetch` to the engine). The route writes nothing to disk. |
| The engine converts it in memory and returns the result. | `src/papyrus/api/main.py:393-432` (`convert_endpoint`) and `:536-553` (`_read`): `_read` collects the upload into a `bytearray`, then `convert_bytes(data, ...)` runs on the bytes. No `tempfile` use anywhere under `src/papyrus`. |
| The service has no disk volume, so uploads are never stored. | `deploy/cloudrun.sh`, the `gcloud run deploy` command (`:68-81`): no volume or mount flag, and no database. Locally, `docker-compose.yml:14-16` runs the engine with `read_only: true` and a `tmpfs` for `/tmp`. |
| The engine's web framework can buffer a large upload in temporary scratch space; it is not a volume. | Starlette (FastAPI's upload parser) spools multipart parts larger than 1 MB to a temporary file while they arrive. Not in this repo's code; stated so the "in memory" claim is not overstated. The scratch space is the container's own filesystem, gone with the container. |
| The network address goes to the engine for the per-minute limit; it is counted in memory and not logged. | `web/app/api/convert/route.ts:37-38` (`x-papyrus-client`); `src/papyrus/api/main.py:143-186` (`_rate_window`, an in-process dict); the log line (`:249-256`) has no address. |
| Download all and the agent package are built in the browser. | `web/lib/package.ts:7` (`fflate` `zipSync`), `:32-58` (`zipAll`, `packageZip`); called from `web/components/Converter.tsx`. |
| A converted public link is treated as fresh for 24 hours, keyed by the link, and may stay in provider cache storage until evicted. | `web/lib/server/convert-link.ts:15` (`LINK_CACHE_HOURS = 24`), `:71-74` (`unstable_cache(..., ["link-conversion-v1", link], { revalidate })`). `revalidate` marks an entry stale after 24 h; it does not delete it, so the entry can persist until the platform evicts it. Pinned by `web/lib/privacy.test.ts`. |
| Failures are never cached. | `web/lib/server/convert-link.ts:4` and `:75-77`: errors are thrown inside the cached function, and `unstable_cache` does not store a thrown error. |
| The Markdown route sends cache headers matching the 24-hour freshness. | `web/app/api/link/[...link]/route.ts:36`: `public, s-maxage=86400, stale-while-revalidate=3600`. Pinned by the test (`86400` = `LINK_CACHE_HOURS * 3600`). The page does not promise a deletion time (see the row above). |
| The address of a converted public link appears in Vercel request logs. | The link is the URL path of the request (`web/app/[...link]/page.tsx`, `web/app/api/link/[...link]/route.ts`); platform logging, not repo code. |
| Uploaded files never pass through the link cache. | `web/lib/server/convert-link.ts:4`; `web/app/api/convert/route.ts` does not import `convert-link`. |
| Links to private addresses are refused. | `web/lib/server/link-fetch.ts:225-250` (blocked address, credentials and port checks) and its tests. |
| A share link carries its excerpt inside the address, with no copy kept. | `web/lib/share.ts:4` (design note), `:107-120` (payload: file name sliced to 60, format, title, headline, excerpt lines, counts), `web/app/api/share/route.ts:16` (`gzipSync` to base64url, nothing written). Never expires: no store to expire from. We keep no database or file copy; but the excerpt is in the URL path `/s/<token>` and in the `POST /api/share` body, so Vercel request logs record it when created and opened (platform behaviour, not repo code). |
| Vercel Web Analytics records page views. | `web/app/layout.tsx:2,46` (`<Analytics />`). "Cookieless" is Vercel's documentation, as noted in `web/lib/analytics.ts:4`. |
| Fourteen custom events, with these properties and no others, and never a file name, URL, domain or content. | `web/lib/analytics.ts` (`EVENTS`). Call sites: `conversion_started`, `conversion_completed`, `conversion_failed`, `batch_started`, `batch_completed`, `output_copied` (converter), `output_downloaded`, `zip_downloaded`, `share_created` in `components/Converter.tsx`; `url_converted`, `output_copied`, `output_downloaded` in `components/LinkResult.tsx`; `tool_used` in `tools/ToolHost.tsx`; `sponsor_clicked` in `Sponsors.tsx`; `docs_viewed` in `docs-site/lib/analytics.ts`; `api_key_created` is declared and fired server-side in a later stage. The format is the engine's format id (from the extension before conversion), sizes and durations are bands (`sizeBucket`, `durationBand`). `lib/analytics.test.ts` fails if a `track()` call carries a name, filename, url, domain or href, or if `/privacy` omits an event. |
| Events do not record duration or outcome. | The call sites above pass no timing and no status. (The brief for this page expected both; the code carries neither, so the page says it does not.) |
| One web-server log line per upload: bytes, status, three timings. | `web/app/api/convert/route.ts:106-110`: `{ convert: { bytes, status, read_ms, engine_ms, body_ms } }`. No file name or content. |
| One engine application log line per request: method, path, status, duration, request ID. uvicorn also writes its own access line, showing the connecting proxy's address. | `src/papyrus/api/main.py:249-256` (`"%s %s %d %d %s"`); request ID from `:222-246`. The file name is in the multipart body, not the path (`@app.post("/v1/convert")`, `:393`). |
| Vercel and Google Cloud keep their own infrastructure logs. | Platform behaviour, not repo code: the site is hosted on Vercel (a platform setting, no config file in the repo), the engine on Cloud Run (`deploy/cloudrun.sh`). |
| No LLM in the conversion path. | `AGENTS.md` and `src/papyrus` (deterministic parsers into the Document IR); nothing under `src/papyrus` calls a model API. |
| Everything runs locally with `docker compose up`, site on port 3473. | `docker-compose.yml:3-4,21-25`; README.md:261. |
| Papyrus Dev account data (email, identity, hashed keys, usage, form) and deletion. | Not built yet. The page marks the section as applying once Papyrus Dev opens, and states what the account will hold. Revisit when accounts ship. Today the access request is a public GitHub issue: `web/lib/site.ts:12` (`DEV_ACCESS_URL`). |

## /terms facts

| Statement | Evidence |
| --- | --- |
| Hosted limits: 4 MB per file, first 40 pages, per-minute rate limit. | `deploy/cloudrun.sh:31,80` (`PAPYRUS_MAX_FILE_BYTES=4194304`, `PAPYRUS_MAX_PDF_PAGES=40`, `PAPYRUS_RATE_LIMIT_PER_MINUTE=20`). |
| The code is Apache-2.0; PDF support uses PyMuPDF (AGPL-3.0). | `LICENSE`; `web/components/SiteFooter.tsx:67`. |
