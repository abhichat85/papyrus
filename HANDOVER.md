# Handover

The state of the public launch, written so the next session (on any
account) can pick it up cold. Read [AGENTS.md](AGENTS.md) first for the
rules of the repo; this file only covers where the work stands.

Last updated: 2026-12-14.

## Where things stand

### Done and on `main`

PR #42 fixed the three launch blockers from the readiness review:

1. **A small ZIP could expand without limit.**
   - Before this, a 3.4 MB upload produced 196M characters of Markdown and peaked at 2.5 GB of RAM.
   - Fix: the archive parser now checks each member's declared size before reading it.
     All members, nested archives included, share one ceiling (`PAPYRUS_MAX_ARCHIVE_BYTES`).
     A member over the per-file limit is skipped with a note and is not counted as billable pages.
   - Main files: `src/papyrus/parsers/archive.py` and `src/papyrus/pages.py`.
2. **DOCX, PPTX, XLSX and EPUB had no size or time bounds.**
   - Before this, a 135 KB DOCX ran for more than 120 s.
   - These formats now get the archive-size check, and XML/HTML parts over 1 MB get a compression-ratio check (`src/papyrus/utils/zipguard.py`).
   - All four now honour `PAPYRUS_MAX_SECONDS`.
   - The DOCX slowness was python-docx's `Paragraph.style`, which cost about 1 ms per call and ran 4 times per paragraph.
     `_DocxStyleNames` in `parsers/office.py` replaces it.
   - Tests: `tests/test_expansion.py`.
3. **`POST /api/share` signed any payload, so anyone could mint Papyrus-branded phishing pages.**
   - The route is deleted.
   - `/api/convert` now signs the share link itself (`web/lib/server/share-link.ts`) and returns it as `share`.
   - A test fails if anything else calls `encodeToken(`.

The deploy scripts set the expansion ceiling to 32 MB for the demo engine
(`deploy/cloudrun.sh`) and 80 MB for the API (`deploy/cloudrun-api.sh`).

### Dependency upgrades

- **Merged 2026-12-14:**
  - PR #43: the web-deps group, lucide-react 1.x, marked 18. The sanitizer is unchanged; two content tests moved with marked's CommonMark output.
  - PR #48: docs-site fumadocs-core 16.20.2 and next 16.5.1, web fflate and ws, and the exact `react`/`react-dom`/types pins restored.
  - Dependabot closed #37, #38, #40, #44, #46 and #47 as covered.
- **Open, ready to take (patch/minor only, opened after #48):**
  - #50 (web): lucide-react 1.90, marked 18.4.1, @playwright/test 1.66.
  - #49 (docs site): fumadocs-core 16.20.4, @types/node 26.6.12.

  **Next step:** wait for green CI on each, then merge with a merge commit.
  If one shows a conflict, Dependabot rebases it by itself; wait for that rather than editing its branch.
  Keep exact pins exact: npm writes `^` on `npm install pkg@x`.

### Declined for now (left open on purpose)

| PR | Upgrade | Why it waits |
| --- | --- | --- |
| #36 | typer `<0.30` | typer 0.29.3 still prints `<bool>`/`<str>` on every `--help` row. `tests/test_cli.py` pins `<0.28` for exactly this. |
| #39 | TypeScript 7 | typescript-eslint does not support TS 7.0 yet. |
| #41 | ESLint 10 | eslint-plugin-react (via eslint-config-next) crashes loading `react/display-name`. |
| #45 | fumadocs-mdx 16 (docs site, now 16.1.2) | A rewrite, not a bump: the `fumadocs-mdx` CLI and `defineDocs`/`runtime/server` are gone (new satteri compiler, Vite/Rolldown peers). `docs-site/source.config.ts`, `lib/source.ts` and the CI step `npx fumadocs-mdx` need porting. Treat it as its own task. |
| #10 | Release 1.0.0 | Draft. Do not merge until PyPI is set up and the founder says go. |

## What only the founder can do

None of these can be done from a cloud session: it has no Google Cloud or
Vercel login.

**Status on 2026-12-14: not done.** `GET https://papyrus-web.vercel.app/api/share`
still answers 405, so the live site still runs the old share route (anyone
can mint branded share pages). After a redeploy it answers 404. That is a
safe way to check.

1. **Redeploy the engine and the API** so the new limits take effect:
   ```
   PROJECT=<gcp-project> ./deploy/cloudrun.sh
   PROJECT=<gcp-project> ./deploy/cloudrun-api.sh
   ```
2. **Set `SHARE_SECRET` on Vercel, then redeploy the site.**
   Without it the Share button says share links are not set up.
   ```
   cd web && vercel env add SHARE_SECRET production   # value: openssl rand -hex 32
   cd web && vercel deploy --prod
   ```
3. **The founder-gated items on the release checklist in PR #10**, PyPI included.

## Gotchas for the next session

- **Python environment.** A fresh cloud container has no editable install.
  Create a venv, `pip install -e ".[api,dev]"`, and put its `bin` first on
  `PATH`. `tests/test_launch_check.py` runs a bare `python` and needs PyMuPDF.
- **Generated files.** After editing `CHANGELOG.md`, run
  `python scripts/sync_web_content.py`. After changing a documented number,
  run `python scripts/claims_check.py --write`.
- **Privacy evidence.** `docs/privacy-evidence.md` cites `file:line`. Moving
  code in `web/` shifts those lines, and `scripts/check_privacy_evidence.py`
  fails until they are fixed.
- **Public pages.** Everything under `docs/` (top level, `guides/`, `dev/`)
  is published on the docs site. Keep internal notes like this one out of
  it.
- **Production.** Do not load-test or attack the live engine. Probe limits
  against a local engine started with the production env values.

## Prompt to continue

Paste this into a new session on the `abhichat85/papyrus` repository:

> Read HANDOVER.md and AGENTS.md. Then:
> 1. Check CI on Dependabot PRs #49 and #50. If green and mergeable, merge each with a
>    merge commit. If one fails, root-cause it and fix it on a `claude/` branch in a
>    new PR. Do not skip or weaken tests.
> 2. For #36, #39 and #41, check whether
>    a newer typer, typescript-eslint or eslint-plugin-react has fixed the blocker listed
>    in HANDOVER.md. Take an upgrade only if the full checks pass. Leave #45 (a docs-site
>    migration) unless I ask for it.
> 3. Do not touch PR #10 or deploy anything. Report what is still waiting on me.
> 4. Update HANDOVER.md to match what you did.
