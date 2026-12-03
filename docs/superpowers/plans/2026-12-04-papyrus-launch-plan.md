# Papyrus Launch Plan — build + distribution, launch Thu 10 Dec 2026

**Date:** 2026-12-04 · **Status:** approved scope (decisions recorded in §7)

This plan folds every document in the repo into one scope:

| Document | What it contributes |
|---|---|
| `README.md`, `AGENTS.md`, `docs/ARCHITECTURE.md` | The engine's promises and rules. Launch-ready means every README claim holds on real files. |
| `docs/superpowers/specs/2026-12-04-papyrus-free-tools-site-design.md` | The consumer site (hero converter, URL trick, browser tools, sponsor slots) and the X-led launch with a kill rule. Adopted, with the amendments in §3. |
| `bench/corpus.json` (new) | 38 public real-world documents. Today's stress test, and the builder launch's benchmark. |

Building is half the job. Each track below ends in something a stranger can
find, try in one step, and share.

## 1. Where things stand (end of Fri 4 Dec)

Done today, uncommitted, all 867 tests passing, lint clean:

- **Real-world stress test.** 38 public documents (arXiv papers, IRS forms,
  Fed tables, Apache POI's user-reported Word/PowerPoint/Excel files,
  Wikipedia, Python docs, a notebook, a large CSV). `bench/fetch.py` and
  `bench/run.py` rebuild it.
- **Fixed:** a workbook with a chart sheet failed entirely (now skipped
  with a warning, and one bad sheet no longer sinks the rest); duplicate
  H1 at the top of PDFs; a leading `---` that tools read as frontmatter;
  float noise in chart tables (`8.200000000000001`); borderless academic
  tables with rows stacked into one cell are split back into rows.
- **PyPI-ready:** `mcp` is a core dependency, so
  `uvx --from papyrus-engine papyrus-mcp` works with nothing to know;
  project URLs and classifiers added; `twine check` passes. Not published.
- **License:** README now discloses that PyMuPDF is AGPL-3.0.
- **Pinned** `pymupdf>=2.2,<2.3` so output is reproducible.

Found, not yet fixed:

- **The engine no longer fits on Vercel.** PyMuPDF 2.x ships an ONNX layout
  model (`pymupdf-layout` + `onnxruntime`). Installed for Linux the engine
  is **303 MB**; Vercel's Python function limit is 250 MB. The live engine
  is an August build on the old PyMuPDF, so the hosted demo produces worse
  tables than a local install, and **any redeploy will fail** because
  `requirements.txt` floats to the newest PyMuPDF.
- **The layout model is worth keeping.** Without it the GPT-3 paper finds
  0 of 51 tables and the Attention paper loses Tables 1–2 while figures
  become garbage 33-column tables. Cost: ~0.25 s/page locally.
- **Every drop on the site runs three conversions** (chunk, compare,
  convert). With the model on, that triples a cost that is already the
  bottleneck.
- Word charts and Excel cell comments are not extracted (pptx charts are).
- No comparison against MarkItDown / Docling exists yet.

## 2. Tracks

| Track | Outcome by launch | Owner |
|---|---|---|
| **A. Engine** | Every README claim true on the public corpus; published on PyPI; MCP one-liner works | Claude |
| **B. Hosting** | Full-quality engine on a host that fits it, closed behind the web proxy, rate-limited, spend-capped | Claude builds; founder owns accounts |
| **C. Site** | The free-tools spec, amended (§3) | Claude |
| **D. Proof** | Public benchmark: Papyrus vs MarkItDown vs Docling on `bench/corpus.json` | Claude |
| **E. Distribution** | Assets, listings, posts and seeding in §5 | Founder posts; Claude drafts and builds assets |

## 3. Amendments to the free-tools spec

1. **Hosting (§6–7 of the spec):** approach A no longer works (see §1).
   **Decided:** engine in a scale-to-zero container (Google Cloud Run or
   Fly.io, ~₹0 idle, well inside ₹10k); web stays on Vercel. Hosted output
   is then exactly what people install.
2. **One conversion per drop.** Add an option to `/v1/convert` that also
   returns the compare excerpt and chunks from the same parse. This is
   API wiring, not the parser → IR → renderer pipeline the spec protects.
3. **Honest format count.** The spec says "22 formats"; that list includes
   `binary`, `unknown` and `ole2 (unsupported)`. Use the README's 15, which
   matches the spec's own anti-goal: no padded numbers.
4. **Hosted page cap.** ~0.25 s/page locally, slower on shared CPUs. Cap
   hosted PDFs (start at 100 pages) with a plain message pointing large
   files to `uvx` / Docker. Measure on the real host before choosing.
5. **Tool count — decided: 20–25 polished tools**, not 35–50. Every one QA'd
   on phone and desktop; more are added in launch week only where a
   category shows traction.
6. **Builder launch gets a real hook:** the benchmark (track D) and the
   one-line MCP install, not "another converter".
7. **License line:** Papyrus stays Apache-2.0, with the AGPL disclosure now
   in the README. The hosted engine is a network service using AGPL
   PyMuPDF, so the site keeps a visible link to the engine's source.

8. **Kill rule, made reachable.** The launch account has under 1k
   followers, so "~1,000 bookmarks on one X post" would kill the project
   for lack of reach, not lack of demand. Proposed rule: by Thu 17 Dec,
   continue if **any one** holds — an X post past ~1,000 bookmarks (own or
   a quote/repost by a bigger account), Show HN on the front page, 300+
   GitHub stars, or 5,000+ unique site visitors. Otherwise stop building.

## 4. Schedule

Fri 4 Dec is day 0. Launch is **Thu 10 Dec**, a good Show HN day.

| Day | Build | Distribution |
|---|---|---|
| **Fri 4** | Engine hardening (done). Founder decisions (§7). Commit. | Reserve handles; check the X account. |
| **Sat 5** | Engine container + secret header + per-IP rate limit + spend cap. One conversion per drop. Hosted page cap measured. | Publish to PyPI (founder runs `uv publish` with their token). Submit to MCP Registry, Smithery, Glama, mcp.so, PulseMCP; PR to awesome-mcp-servers. |
| **Sun 6** | Benchmark: MarkItDown + Docling on the corpus, scored per document; fix the worst Papyrus losses. Site day 1 (spec §8): hero reframe, Copy for ChatGPT, token fit, samples, analytics. | Write the benchmark post (results, method, corpus, where Papyrus loses). |
| **Mon 7** | Site day 2: URL trick with SSRF protection, cache, `?format=md`, noindex, generic OG. Tool registry + first tools. | Draft all X posts (spec §9 hooks) and the Show HN text. |
| **Tue 8** | Site day 3: remaining tools, sponsor slots, builder section, sitemap, OG images. QA on desktop, phone, and inside the X in-app browser. | Record the URL-trick demo and before/after screenshots. |
| **Wed 9** | Freeze. Load test the engine at 10× expected traffic. Soft launch to 10–20 people for bugs only. | Line up 20–30 people to try it and reply on launch day. Never ask for HN upvotes — HN penalises voting rings. |
| **Thu 10** | **Launch.** Fix-forward only. | 8:00 PT / 21:30 IST: Show HN + X mass-hook post. Founder answers every HN comment for 4 hours. |
| **Fri 11 – Wed 16** | Fix what launch surfaces. | One X post per day (URL trick, single tools, benchmark). r/LocalLLaMA (Fri 11). Benchmark article on dev.to + LinkedIn. Sponsor DMs only after a post shows traction. |
| **Thu 17** | **Kill check** (spec §9): no post past ~1,000 bookmarks → stop building, leave it up. | Write up numbers either way; that post is the credibility asset. |

## 5. Distribution

| Channel | Audience | Asset | When | Success signal |
|---|---|---|---|---|
| X, "thank me later" posts | Everyday AI users | Before/after card, URL-trick video | Daily from Thu 10 | ~1,000 bookmarks on one post |
| Show HN | Builders | Benchmark + `uvx` one-liner + URL trick `?format=md` | Thu 10, 8:00 PT | Front page; GitHub stars |
| r/LocalLLaMA | Local-first builders | Benchmark, "no LLM, runs offline" | Fri 11 | Top of day |
| MCP directories + awesome lists | Agent users | One-line install | Sat 5 onwards | Installs, stars |
| PyPI | Python devs | `pip install papyrus-engine` | Sat 5 | Downloads |
| dev.to / LinkedIn | Builders, hiring managers | Benchmark write-up | Sat 12 – Mon 14 | Credibility, inbound |
| Sponsors (DM) | Seed-stage AI infra / RAG / vector DB | Traffic numbers | After traction | One paid slot |

Viral loops already in the product: the share card (`/s/[token]`), and the
URL trick, which leaves the site's address in every link people share.

**Small-account X playbook (launch account < 1k followers).** X is a
multiplier here, not the engine; HN, Reddit and the MCP directories carry
day one. To borrow reach on X:

- **Replies before posts.** From Mon 7, reply with a before/after card
  under popular posts complaining that ChatGPT/Claude mangle PDFs or
  tables. Useful replies, not spam: one per thread, only where it answers.
- **Curators.** Wed 9: send the URL trick and demo video to 10–15 accounts
  and newsletters that feature free AI tools (founder picks the list).
  One quote-post from a large account is worth the whole posting plan.
- **Proof travels.** Each HN/Reddit milestone becomes the next X post
  ("#3 on Hacker News today" with the screenshot), so the small account
  posts evidence rather than claims.
- **Seed list.** 20–30 people who will try it on launch day and reply with
  what they converted. Real usage, real replies; never a request to like
  or upvote.

## 6. Launch-ready checklist (engine)

- [x] 867 tests, lint and format clean
- [x] Stress test on 38 public documents; only the two corrupt fuzzer files fail, with a typed `ParseError`
- [x] Package builds, `twine check` passes, MCP starts from a plain `uvx`
- [x] AGPL disclosure
- [ ] Published to PyPI; README install commands verified from PyPI
- [ ] Hosted engine on the new host returns the same Markdown as local for the corpus
- [ ] Benchmark published with method and corpus
- [ ] Commit, CI green on 3.11–3.13

## 7. Founder decisions

Decided 2026-12-04:

1. **Engine hosting:** container (Cloud Run or Fly.io); web on Vercel.
2. **Scope:** tools site **and** builder track.
3. **Tools at launch:** 20–25 polished.
4. **Launch X account:** under 1k followers → small-account playbook (§5)
   and the multi-channel kill rule (§3.8).

Still open, needed by Sat 5 unless noted:

- **Container provider and account:** Cloud Run (needs a GCP project with
  billing) or Fly.io (needs a Fly account). Either fits the budget.
- **PyPI account** to publish `papyrus-engine` (founder runs the upload).
- **Kill rule amendment** (§3.8): accept or keep the spec's original.
- From the spec: Vercel plan (Hobby forbids commercial use, so sponsors
  need Pro), domain and name (by Tue 8, else `papyrus-web.vercel.app`),
  sponsor prices (not blocking), curator list (by Wed 9).
