#!/usr/bin/env bash
# Run every command the developer docs show, against the test fixtures.
#
# tests/test_docs.py requires each line of a ```bash fence in docs/*.md and
# docs/guides/*.md to appear here verbatim, and each ```python fence to appear
# here or in scripts/doc_integration_snippets.sh (the LangChain and LlamaIndex
# guides, which need those extras), so a page cannot show code CI never ran. Commands that
# cannot run in CI (installing from PyPI, `claude mcp add`, `docker compose up`,
# calls to the live site) live in `sh` or `text` fences.
#
#   bash scripts/doc_commands.sh      # needs `papyrus` on PATH, with [api]
set -euo pipefail
# Pipelines end in `grep ... > /dev/null`, not `grep -q`: -q exits at the first
# match, the writer then fails on a closed pipe, and pipefail fails the step.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURES="$ROOT/tests/fixtures"
[ -f "$FIXTURES/sample.pdf" ] || python "$ROOT/tests/make_fixtures.py"

WORK="$(mktemp -d)"
SERVER_PID=""
HOSTED_PID=""
cleanup() {
  [ -z "$SERVER_PID" ] || kill "$SERVER_PID" 2>/dev/null || true
  [ -z "$HOSTED_PID" ] || kill "$HOSTED_PID" 2>/dev/null || true
  rm -rf "$WORK"
}
trap cleanup EXIT
cd "$WORK"

# The docs name their files report.pdf, contract.docx and so on.
cp "$FIXTURES/sample.pdf" report.pdf
cp "$FIXTURES/sample.docx" contract.docx
mkdir -p docs
cp "$FIXTURES/sample.docx" "$FIXTURES/sample.md" docs/
# ancient.doc is a legacy Word file: detected, refused.
printf '\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1%0512d' 0 > ancient.doc

# Fail on any HTTP error, so a 4xx or 5xx from the API fails the script.
curl() { command curl -fsS "$@"; }

step() { printf '\n==> %s\n' "$*"; }

# ── quickstart.md ─────────────────────────────────────────────────────
step "quickstart"
papyrus --version
papyrus convert report.pdf > /dev/null
papyrus convert report.pdf --chunk -o out/
papyrus convert docs/ -o out/ --recursive
papyrus inspect contract.docx > /dev/null 2>&1
test -s out/report.md && test -s out/report.chunks.jsonl

# ── output.md ─────────────────────────────────────────────────────────
step "output package"
papyrus convert report.pdf --chunk --ir -o out/
test -s out/report.md && test -s out/report.chunks.jsonl && test -s out/report.json
test ! -e out/manifest.json

# ── guides/ci.md ──────────────────────────────────────────────────────
step "ci guide"
test -s out/report.md && test -s out/report.chunks.jsonl

# ── python.md ─────────────────────────────────────────────────────────
step "python"
python - <<'PY'
from papyrus import convert, ConvertOptions

result = convert("report.pdf", ConvertOptions(chunk=True, images="extract"))

result.markdown          # str
result.document.blocks   # the IR: headings, tables, lists, code
result.chunks            # heading-aware chunks with page citations
result.warnings          # list[str]: what Papyrus could not do for you
result.write("out/")     # .md + .chunks.jsonl + assets/
PY
python - <<'PY'
from papyrus import Converter

converter = Converter()
data = open("report.pdf", "rb").read()
result = converter.convert_bytes(data, "report.pdf")
print(result.detection.format, len(result.markdown))
PY
python - <<'PY'
from papyrus import convert, ConvertOptions

chunks = convert("report.pdf", ConvertOptions(chunk=True, chunk_size=800)).chunks
for chunk in chunks:
    print(chunk.index, " > ".join(chunk.heading_path), chunk.pages, chunk.text[:60])
PY
python - <<'PY'
from papyrus import convert, PapyrusError

try:
    convert("ancient.doc")
except PapyrusError as exc:
    print(type(exc).__name__, exc)
PY

# ── configuration.md ──────────────────────────────────────────────────
step "configuration"
python - <<'PY'
from papyrus import convert, ConvertOptions, Limits

options = ConvertOptions(limits=Limits(max_pdf_pages=500, max_seconds=120))
result = convert("report.pdf", options)
print(result.warnings)
PY

# ── http-api.md ───────────────────────────────────────────────────────
step "http api"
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
curl -F file=@report.pdf -F response_format=markdown http://localhost:8787/v1/convert > /dev/null
curl -F file=@report.pdf -F response_format=bundle -o report-papyrus.zip http://localhost:8787/v1/convert
python -m zipfile -l report-papyrus.zip | grep manifest.json > /dev/null
curl -F file=@report.pdf -F include=chunks,manifest http://localhost:8787/v1/convert > include.json
python -c "import json; d = json.load(open('include.json')); assert d['chunks'] and d['manifest']"
curl -F file=@report.pdf http://localhost:8787/v1/chunk > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/inspect > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/detect > /dev/null
curl http://localhost:8787/v1/formats > /dev/null
curl http://localhost:8787/health > /dev/null
curl -s -D - -o /dev/null -F file=@report.pdf http://localhost:8787/v1/convert | grep -i '^x-papyrus-pages: [0-9]' > /dev/null
curl -H "X-Request-Id: nightly-job-42" -F file=@report.pdf http://localhost:8787/v1/detect > /dev/null
curl -s -D - -o /dev/null -H "X-Request-Id: nightly-job-42" -F file=@report.pdf http://localhost:8787/v1/detect | grep -i '^x-request-id: nightly-job-42' > /dev/null

# The error shape the page shows: error, code, detail, request_id.
command curl -s -H "X-Request-Id: nightly-job-43" -F file=@ancient.doc http://localhost:8787/v1/convert > error.json
python -c "
import json
e = json.load(open('error.json'))
assert set(e) == {'error', 'code', 'detail', 'request_id'}, e
assert e['code'] == 'unsupported_format' and e['request_id'] == 'nightly-job-43', e
"

# ── dev.md, dev/keys.md, dev/limits.md (Papyrus Dev) ──────────────────
# Fewer than 10 keyed POSTs: the Free plan's requests a minute.
step "papyrus dev"
if curl http://localhost:8788/health > /dev/null 2>&1; then
  echo "port 8788 is already in use; stop that server and run this again"
  exit 1
fi
PAPYRUS_DEV_KEY="$(python -c 'from papyrus.hosted.keys import new_key; print(new_key())')"
export PAPYRUS_DEV_KEY
export PAPYRUS_DEV_URL=http://localhost:8788
python "$ROOT/scripts/serve_hosted_memory.py" --port 8788 > "$WORK/hosted.log" 2>&1 &
HOSTED_PID=$!
for _ in $(seq 1 30); do
  curl "$PAPYRUS_DEV_URL/health" > /dev/null 2>&1 && break
  sleep 1
done
curl "$PAPYRUS_DEV_URL/health" > /dev/null || { cat "$WORK/hosted.log"; echo "the hosted test server never came up"; exit 1; }
curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/convert" > /dev/null
curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect" > /dev/null
curl -H "x-papyrus-key: $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect" > /dev/null
curl -s -D - -o /dev/null -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/convert" | grep -i '^x-papyrus-pages'
curl -H "Authorization: Bearer $PAPYRUS_DEV_KEY" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/inspect" > inspect.json
python -c "import json; assert 'billable_pages_estimate' in json.load(open('inspect.json'))"
curl "$PAPYRUS_DEV_URL/v1/formats" > /dev/null

# keys.md's 401: no key at all, and something that is not a key.
command curl -s -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect" > nokey.json
command curl -s -H "Authorization: Bearer not-a-key" -F file=@report.pdf "$PAPYRUS_DEV_URL/v1/detect" > badkey.json
python -c "
import json
for name in ('nokey.json', 'badkey.json'):
    e = json.load(open(name))
    assert set(e) == {'error', 'code', 'detail', 'request_id'} and e['code'] == 'unauthorized', e
"

echo
echo "Docs commands: all ran"
