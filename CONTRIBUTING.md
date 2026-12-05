# Contributing to Papyrus

Thanks for helping. Papyrus is a deterministic document-to-Markdown engine, and
most contributions are a new format, a fix for a document that converts badly,
or a test. [AGENTS.md](AGENTS.md) is the full guide to the architecture and the
rules; this file is the short version.

## The one rule

**Parsers never emit Markdown.** A parser builds a Document IR
(`src/papyrus/ir.py`); only `src/papyrus/renderers/markdown.py` knows what
Markdown looks like. If you are about to write a `#` or a `|` inside
`src/papyrus/parsers/`, that string belongs in the renderer.

Other principles to keep in mind: degrade rather than crash (messy input gives a
`Document` with a warning, only unreadable input raises `ParseError`), never
trust a filename, no LLM anywhere in the conversion path, and keep document
order.

## Setup

```bash
git clone https://github.com/abhichat85/papyrus
cd papyrus
uv pip install -e ".[api,dev,mcp]"
```

Python 3.11 or newer. The site in `web/` is a Next.js app; you only need it if
you are changing the site (`npm --prefix web ci`).

## Tests and lint

These are the commands CI runs. Run them before you open a pull request.

```bash
ruff check src tests scripts bench examples
ruff format --check src tests scripts bench examples
pytest -q
```

For the site, from `web/`: `npm run lint`, `npx tsc --noEmit`, `npm test`,
`npm run build`.

Fixtures are generated, not committed. `tests/conftest.py` builds them from
`tests/make_fixtures.py` (and `tests/make_hard_fixtures.py`), so you do not need
to run anything by hand.

## How to add a parser

1. Add the format to `FORMATS` in `detect.py`, with a magic-byte branch if the
   format has one.
2. Create `src/papyrus/parsers/<format>.py` implementing `BaseParser`.
3. Register it in `default_registry()` in `registry.py`. Order matters:
   `TextParser` must stay last, because it accepts everything.
4. Add a fixture generator to `tests/make_fixtures.py`.
5. Add tests that assert on structure (a table is a `Table`, a heading kept its
   level), not on exact output strings. The invariant suite in
   `tests/test_invariants.py` then runs every cross-format property against
   your fixture automatically: valid Markdown, determinism, IR round-trip,
   re-ingestion, truncation and byte-flip fuzzing. Read its failures before
   assuming they are wrong.
6. Cover the unhappy paths: empty file, truncated file, malformed input,
   non-UTF-8 bytes, and something larger than the relevant limit.

## Ship a parser as its own package

A parser does not have to live in this repository. Another package can register
one through the `papyrus.parsers` entry-point group, with no change to core:

```toml
# the plugin package's pyproject.toml
[project.entry-points."papyrus.parsers"]
toy = "papyrus_toy:ToyParser"
```

The entry point loads to a `BaseParser` subclass (or a zero-argument factory
that returns one). Your `parse()` must return the Document IR from
`papyrus.ir`, never Markdown; the renderer is the only thing that writes Markdown.

Plugin parsers load after every built-in and before the plain-text catch-all
(`TextParser`), so a plugin can claim a format Papyrus does not handle but cannot
take over one it does. A plugin that fails to import, construct, or is not a
`BaseParser` is skipped with a warning (`papyrus: skipped parser plugin <name>`);
it never stops the built-ins from loading. A plugin's `priority` is clamped to
100-899, so it always resolves after the built-ins and before the catch-all.
Discovery runs once per process, so install or change a plugin and restart.

## Do not commit binary fixtures

Never commit a generated binary: no PDFs, Office files, images, archives or
other blobs in `tests/fixtures/` or anywhere else. Write a generator in
`tests/make_fixtures.py` that builds the file from code, so the repository stays
small, reviewable and free of documents nobody can audit. The same goes for
sample documents; `scripts/make_samples.py` rebuilds those.

## Deploying the site

Maintainers deploy `web/` with `scripts/deploy_site.sh` (venv active). It rebuilds
the gitignored demo samples, refuses to deploy without them, then checks the
pages and every sample live.

## Pull requests

- One change per pull request, with a test that fails without it.
- Update the README or docs when observable behaviour changes, and add a line to
  the `Unreleased` section of [CHANGELOG.md](CHANGELOG.md).
- Do not weaken a limit in `Limits` to make a test pass.
- Do not add a dependency that duplicates one already present.
- Run the thing and read the Markdown it produced. "It should work" is not done.

## Reporting problems

Use the issue forms for bugs and parser requests. For a security problem, do not
open an issue; follow [SECURITY.md](SECURITY.md).

By contributing you agree that your work is licensed under the Apache License
2.0, and you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
