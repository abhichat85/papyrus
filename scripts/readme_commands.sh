#!/usr/bin/env bash
# Run every command the README shows, against the test fixtures.
#
# tests/test_readme.py requires each line of a ```bash fence in README.md to
# appear here verbatim, so the README cannot show a command CI never ran.
# Commands that cannot run in CI (installing from PyPI, `claude mcp add`,
# `docker compose up`, calls to the live site) live in `sh` or `text` fences.
#
#   bash scripts/readme_commands.sh      # needs `papyrus` on PATH, with [api]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURES="$ROOT/tests/fixtures"
[ -f "$FIXTURES/sample.pdf" ] || python "$ROOT/tests/make_fixtures.py"

WORK="$(mktemp -d)"
SERVER_PID=""
cleanup() {
  [ -z "$SERVER_PID" ] || kill "$SERVER_PID" 2>/dev/null || true
  rm -rf "$WORK"
}
trap cleanup EXIT
cd "$WORK"

# The README names its files report.pdf, deck.pptx and so on.
cp "$FIXTURES/sample.pdf" report.pdf
cp "$FIXTURES/sample.pptx" deck.pptx
cp "$FIXTURES/sample.docx" contract.docx
cp "$FIXTURES/sample.xlsx" model.xlsx
mkdir -p docs/nested
cp "$FIXTURES/sample.docx" "$FIXTURES/sample.md" docs/
cp "$FIXTURES/sample.csv" docs/nested/

# Fail on any HTTP error, so a 4xx or 5xx from the API fails the script.
curl() { command curl -fsS "$@"; }

step() { printf '\n==> %s\n' "$*"; }

# ── Installation ──────────────────────────────────────────────────────
step "Installation"
papyrus --version

# ── CLI quickstart ────────────────────────────────────────────────────
step "CLI quickstart"
papyrus convert report.pdf > /dev/null
papyrus convert deck.pptx -o out/
papyrus convert report.pdf --chunk -o out/
papyrus convert docs/ -o out/ --recursive
papyrus inspect contract.docx > /dev/null 2>&1
papyrus convert model.xlsx --stored-values > /dev/null
papyrus formats > /dev/null 2>&1
test -s out/report.md && test -s out/report.chunks.jsonl

# ── Python quickstart ─────────────────────────────────────────────────
step "Python quickstart"
python - <<'PY'
from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True, images="extract"))

result.markdown          # str
result.document.blocks   # the IR — headings, tables, lists, code
result.chunks            # heading-aware chunks with page citations
result.write("out/")     # .md + .chunks.jsonl + assets/
PY

# ── REST API ──────────────────────────────────────────────────────────
step "REST API"
if curl http://localhost:8787/health > /dev/null 2>&1; then
  echo "port 8787 is already in use; stop that server and run this again"
  exit 1
fi
papyrus serve --port 8787 > "$WORK/serve.log" 2>&1 &
SERVER_PID=$!
for _ in $(seq 1 30); do
  curl http://localhost:8787/health > /dev/null 2>&1 && break
  sleep 1
done
curl http://localhost:8787/health > /dev/null || { cat "$WORK/serve.log"; echo "papyrus serve never came up"; exit 1; }
curl -F file=@report.pdf http://localhost:8787/v1/convert > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/chunk > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/inspect > /dev/null
curl http://localhost:8787/v1/formats > /dev/null
curl http://localhost:8787/health > /dev/null

echo
echo "README commands: all ran"
