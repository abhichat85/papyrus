# Papyrus Free Tools Site — Design

**Date:** 2026-12-04 · **Status:** draft, awaiting approval · **Time box:** 3 build days + 7 launch days

## 1. Intent

Turn Papyrus's existing converter into a free, no-signup utility site for
everyday AI users, in the shape of the Jellykit play: a broadly useful site
that people bookmark, posted to X in a "thank me later" format, and paid for
by sponsor slots once traffic is visible.

Why: the founder wants quick cash. This is a cheap, time-boxed shot at
distribution that can convert to sponsor revenue in weeks. It is **not** a
new company, it does not compete for Propel's roadmap, and it is killed if
it does not take off (see §9).

Success, in order:

1. Live and solid on a public URL by the end of Day 3.
2. One launch post passes ~1,000 bookmarks within the 7 launch days.
3. At least one paid sponsor slot sold.

## 2. Audience

**Primary:** everyday AI users — students and office workers who paste PDFs,
slide decks and spreadsheets into ChatGPT or Claude and get mangled tables,
lost headings, or hit upload/context limits.

**Secondary (lower on the page):** AI builders — the `chunks.jsonl` output,
the MCP server and the API. This section is what sponsors (seed-stage AI
infra, RAG, vector DB and agent-tool startups) need to see to believe the
audience is relevant to them.

The homepage hook speaks to the primary audience only. Builder language
(RAG, chunks, MCP, IR) does not appear above the fold.

## 3. Goals

### 3.1 Hero: "Make any file AI-ready"

The existing converter (`web/components/Converter.tsx`), reframed for
everyday users:

- Drop a file → clean Markdown. Already works for 22 formats.
- **Copy for ChatGPT / Claude** as the primary button (the existing `copy`
  becomes this). Download `.md` as secondary.
- Token count shown in plain words ("~12,400 tokens — fits in ChatGPT").
  The engine already returns `token_estimate`; the context-window fit
  labels are a small lookup table in the web app.
- **Before / after**: the existing `/v1/compare` result. This is the main
  shareable artifact. *(Builder's call, from the review:)* the baseline in
  `src/papyrus/compare.py` is a plain text extraction (PyMuPDF `get_text`
  for PDFs, paragraphs only for Word), which is **not** what ChatGPT does
  with an uploaded file. So the card never says "what ChatGPT sees". On
  Day 1, copy-paste each sample file from a normal PDF viewer / Word into a
  text box. If the result matches the baseline, label it **"plain
  copy-paste"**; otherwise label it **"plain text extraction"**. The same
  label is used everywhere: hero, share card, OG image, launch screenshots.
- **Share card**: the existing `/s/[token]` share page and OG image, kept.
  Its copy is reframed for everyday users.
- Sample files one click away (the existing `make samples` output), so a
  visitor without a file to hand still sees the before/after.

### 3.2 URL trick: put the site's address in front of any link

The main viral loop, modelled on Gitingest ("hub" → "ingest") and Jina
Reader (`r.jina.ai/<url>`): a one-line trick that is easy to tweet, works as
a demo, and leaves a link behind every time someone uses it.

- `<site>/<any public URL>` opens a page that fetches the file, converts it
  and shows the same result view as the hero: before/after, token fit,
  Copy for ChatGPT, download.
- Works for any public URL whose content type Papyrus supports: PDF, DOCX,
  PPTX, XLSX, CSV, EPUB, and plain HTML pages. Plain HTTP fetch only, so
  pages that need JavaScript to render come out poorly; that is accepted.
- **Plain Markdown for agents and scripts:** `?format=md`, or a request
  with `Accept: text/markdown`, returns the raw Markdown instead of the
  page (as `r.jina.ai` does). This is what makes the trick spread among
  builders.
- Next.js collapses `https://` in a path to `https:/`. The route accepts
  both forms, and a bare `arxiv.org/...` gets `https://` added.
- Existing routes (`/tools`, `/s`, `/api`, static files) take priority over
  the catch-all.

**Safety (non-negotiable):**

- `http`/`https` only. Resolve DNS and refuse private, loopback,
  link-local and cloud-metadata addresses. Re-check on every redirect,
  with at most 3 redirects.
- Stream the download with the same size cap as uploads (§7) and a ~15 s
  timeout. Allowlist content types. Never forward cookies or auth.
- An honest User-Agent naming the service.
- The fetch happens in the web layer. The web layer then sends the bytes
  to the engine through the same secret-protected proxy (§7). The engine
  never fetches URLs itself and stays unchanged.
- Same per-IP rate limit as the converter.

**Caching and pages:**

- Results are cached by URL for 24 hours, so a link shared 10,000 times
  converts once. The page says so ("public documents are cached for 24
  hours; uploaded files are never stored").
- URL-mode pages are `noindex`, so the site never becomes a search-indexed
  mirror of other people's documents.
- The link preview (OG image) is generic: filename + "→ AI-ready Markdown".
  It never runs a conversion when a crawler fetches the link.

### 3.3 Browser tools: 35–50 at launch

Simple tools that run entirely in the browser (no upload, no server cost),
grouped into categories. The homepage shows a live count derived from the
tool registry — never a hand-typed number.

Minimum set (builder may add more within the time box):

| Category | Tools (minimum) |
|---|---|
| **AI-ready** | Papyrus converter (hero), token counter, text splitter for context windows, "clean pasted PDF text" (remove hard line breaks/hyphenation), Markdown table builder, Markdown preview, HTML → Markdown |
| **PDF** | merge, split, extract pages, rotate, reorder, images → PDF |
| **Images** | compress, resize, convert (PNG/JPG/WebP), crop, HEIC → JPG |
| **Text** | word/character count, case converter, remove duplicate lines, sort lines, find & replace, text diff |
| **Data** | CSV → Markdown table, CSV ↔ JSON, JSON formatter/validator, Excel → CSV |
| **Study & work** | citation formatter (APA/MLA from manual fields), reading-time estimator, GPA/percentage calculator, Pomodoro timer |

Each tool:

- has its own static page at `/tools/<slug>` with title, description and
  OG metadata (indexable, linkable, shareable);
- carries a visible badge: **"Runs in your browser"** or, for the Papyrus
  converter only, **"Converted on our server, never stored"**;
- works on a phone;
- is listed only if it works. No placeholders, no "coming soon" entries in
  the count.

### 3.4 Sponsor slots

- A **"Sponsored by"** strip on the homepage (logo + one line + link).
- One **contextual slot per tool category** (e.g. a RAG/vector DB sponsor on
  the AI-ready tools).
- A **"+ Your brand here"** tile linking to the founder's X DMs and an email.
- Sponsors are a hardcoded config file (`web/lib/sponsors.ts`), edited and
  redeployed by hand. All sponsor links carry UTM parameters.
- No self-serve checkout. Payment is a Stripe payment link created by the
  founder per deal.

### 3.5 Builder section (lower on the homepage)

Reuse the existing `#mcp`, `#pipeline` and `#formats` sections, trimmed:
`chunks.jsonl` download, the MCP install snippet, self-hosting (Docker /
`papyrus serve`) and the GitHub link. No hosted public API is advertised
(see §7, engine access). The URL trick's `?format=md` mode (§3.2) is the
one public, rate-limited way to get Markdown without the page, and the
builder section shows it with a `curl` example. Existing sections that
only make sense to builders (`#why` deep-dive, `#local`) move below this
or are cut.

### 3.6 Measurement

Cookieless analytics with these events:

| Event | Why |
|---|---|
| `file_converted` (format, size bucket) | Hero usage |
| `url_converted` (source domain, format, page or `?format=md`) | Is the URL trick spreading, and to builders or to everyday users |
| `copied_for_ai` | The core value moment |
| `share_created` | Viral potential |
| `tool_used` (slug) | Which tools earn their place |
| `sponsor_clicked` (sponsor, slot) | Proof for sponsors |

Sponsor reports are built from `sponsor_clicked` plus page views.

## 4. Non-goals

- Accounts, saved history, payments or self-serve sponsor checkout.
- Any LLM call (summaries, chat-with-PDF). Papyrus stays deterministic.
- OCR for scanned PDFs (the `[ocr]` extra stays off; Tesseract is not on
  Vercel).
- Running the Papyrus engine in the browser (see §6, approach B — the
  upgrade path if this takes off).
- An SEO content programme beyond per-tool pages and a sitemap.
- Languages other than English.
- Any token, coin or crypto tie-in.

## 5. Anti-goals

The site has failed even if it technically works when:

- **It falls over or the bill explodes on a spike.** A viral post with a
  dead link is the worst outcome.
- **The privacy claim is untrue.** The converter uploads files. The site
  never says "nothing leaves your device" about the converter.
- **The numbers are fake.** No invented user counts, no "trusted by"
  claims. Traffic numbers appear only once they are real.
- **Tools are broken or padded.** Jellykit's advertised tool count did not
  match its own categories and its replies called it "slop". Every listed
  tool must work.
- **The engine changes.** The site does not touch Papyrus's architecture
  rule (parsers never emit Markdown; renderers never parse files). If the
  site needs something the engine can't do, it goes in the web app or is
  cut.

## 6. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| **A** | Keep the engine as a Vercel Python function and the Next.js app on Vercel (both already live: `papyrus-engine.vercel.app`, `papyrus-web.vercel.app`), add rate limits and a spend cap, and add browser-only tools around it | Fastest: engine, converter, compare and share already exist and are deployed. Files are uploaded, so no "nothing leaves your device" claim. Per-request compute cost. | **Chosen** |
| B | Run Papyrus in the browser via Pyodide | Best privacy and zero server cost, but PyMuPDF's Pyodide build is officially experimental and needs a ~20–30 MB first download. Too risky for 3 days. | Upgrade path if traffic is real |
| C | Engine in a container on Railway/Fly, frontend on Vercel | More control over limits and cost, but more setup and an always-on bill. No benefit at launch scale over A. | Rejected |

The founder framed this around outcomes and handed over the how; A is the
builder's call, recorded here as such.

## 7. Decided constraints

- **Stack:** extend the existing `papyrus/web` app (Next.js 16, React 19)
  and `api/index.py`. No new framework.
- **Hosting:** Vercel. Python function for the engine (60 s max duration,
  already configured), Node runtime for the web proxy. *(Builder's call:)*
  reuse the two existing projects, `papyrus-web` and `papyrus-engine`
  (team "Accord AI", account chatterjee85-1082). The README's demo link
  then points at the new site, which is the same product. Plan: see §11.
- **Engine access** *(builder's call, from the review)*: the engine today
  is public with open CORS (`src/papyrus/api/main.py`), so a rate limit on
  the Next.js routes alone can be bypassed by calling the engine directly,
  and the engine is where the compute bill grows. So the engine closes:
  the `api/index.py` shim requires a shared secret header that only the
  web proxy sends. The proxy forwards the real client IP and enforces the
  per-IP rate limit. Adding this check to the shim is allowed; it is
  deployment wiring, not an engine change (§5 protects the
  parser → IR → renderer pipeline).
- **Calls per drop:** the proxy currently runs three full conversions per
  file (convert, chunk, compare). The builder should cut this to what the
  page actually shows, since it triples compute per drop.
- **Upload limit:** turn on Vercel's large request body beta
  (`VERCEL_SUPPORT_LARGE_REQUEST_BODY=1`, up to 20 MiB) and raise
  `PAPYRUS_MAX_FILE_BYTES` / `PAPYRUS_MAX_UPLOAD_BYTES` to match. Files over
  the limit get a plain message saying so.
- **Abuse and cost:** per-IP rate limit on the convert, compare and chunk
  routes (Upstash Redis or equivalent), and a Vercel spend cap.
- **File handling:** uploaded files are processed in memory and never
  written to storage. The only cache is the 24-hour URL-trick cache of
  public documents (§3.2). Share links keep carrying their excerpt inside the URL (no
  database), as `web/lib/share.ts` already does.
- **Budget:** ₹10,000 total, including the domain.
- **Design language:** keep the existing type (Newsreader / Bricolage
  Grotesque / JetBrains Mono) and colours, with a consumer-friendly layout:
  a big drop zone, plain words, tool grid.
- **License:** Apache-2.0, unchanged.

## 8. Build schedule (3 days)

| Day | Outcome |
|---|---|
| **1** | Engine + web deployed to a public URL with large-body support, rate limits, spend cap and analytics. Hero reframed (copy for ChatGPT, token fit, before/after, samples). Mobile check. |
| **2** | URL trick end to end (§3.2): catch-all route, safe fetch, cache, `?format=md`, noindex, generic OG. Tool registry, `/tools/<slug>` pages, category grid on the homepage, first ~20 browser tools. |
| **3** | Remaining tools to reach 35–50, sponsor strip/slots/"your brand here", builder section trimmed, share card copy, sitemap, OG images, full QA on desktop + phone (including URL-trick links opened from inside the X app). Launch assets: before/after screenshots, a short screen recording, and a URL-trick demo on a well-known public PDF. |

## 9. Launch and kill rule (Days 4–10)

- 5–10 posts on X over 7 days, three kinds:
  - **Mass hook:** "<audience> thank me later" with the before/after card
    (plain copy-paste or plain extraction, as labelled per §3.1, vs the
    Papyrus output).
  - **URL trick:** "put <site>/ in front of any PDF link" with a short
    recording on a well-known public PDF.
  - **Single tools**, one per post.
- One builder launch: Show HN / r/LocalLLaMA, framed around what
  Papyrus does that plain converters don't (tables kept with their
  headers, page anchors) and the `?format=md` trick.
- Sponsor slots are sold by DM **only after** a post shows visible
  traction, to seed-stage AI-infra, RAG, vector DB and agent-tool startups,
  priced in USD per week and paid by Stripe payment link.
- **Kill rule:** if no post passes ~1,000 bookmarks by Day 10, stop
  building. Leave the site up (compute costs nearly nothing idle; a Pro
  plan, if bought, is downgraded) and return focus to Propel.

## 10. Left to the builder

- Exact tools beyond the minimum set, and which JS libraries implement
  them (e.g. `pdf-lib`, canvas-based image processing, `heic2any`,
  `turndown`, a JS tokenizer for the token counter).
- Rate-limit thresholds and the spend-cap amount within the ₹10k budget.
- Analytics provider, as long as it runs cookieless.
- Visual details within the existing design language.
- How existing homepage sections are trimmed or reordered.

## 11. Open — founder's decisions

- **Vercel plan.** Vercel's Hobby plan does not allow commercial use, and
  sponsor revenue is commercial. Hobby also has no spend cap; it pauses at
  its limits. If the team is on Hobby, the site needs Pro (about $20 a
  month per seat), and that monthly cost continues after the kill date
  unless it is downgraded.
- **Domain and name.** Keep "Papyrus" for a consumer audience, and which
  domain to buy. *(Builder's call either way:)* the brand name and base URL
  are configuration, so a late decision costs only copy changes. If
  undecided by Day 3, launch on `papyrus-web.vercel.app`.
- **Launch account.** Which X account posts, and its current reach. Not
  blocking for the build.
- **Sponsor prices.** Weekly USD price for the homepage strip and the
  category slots. Not blocking for the build.
