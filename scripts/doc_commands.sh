#!/usr/bin/env bash
# Run every command the developer docs show, against the test fixtures.
#
# tests/test_docs.py requires each line of a ```bash fence in docs/*.md and
# docs/guides/*.md to appear here verbatim, and each ```python fence to appear
# here as a whole, so a page cannot show a command CI never ran. Commands that
# cannot run in CI (installing from git, `claude mcp add`, `docker compose up`,
# calls to the live site) live in `sh` or `text` fences.
#
#   bash scripts/doc_commands.sh      # needs `papyrus` on PATH, with [api]
#
# The LangChain and LlamaIndex snippets run only when their extra is installed.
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

# Does this Python have the given module? (the extras are optional in CI)
has() { python -c "import $1" > /dev/null 2>&1; }

# ── quickstart.md ─────────────────────────────────────────────────────
step "quickstart"
papyrus --version
papyrus convert report.pdf > /dev/null
papyrus convert report.pdf --chunk -o out/
papyrus convert docs/ -o out/ --recursive
papyrus inspect contract.docx > /dev/null 2>&1
test -s out/report.md && test -s out/report.chunks.jsonl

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

# ── guides/rag-langchain.md ───────────────────────────────────────────
step "rag-langchain"
if has langchain_core; then
python - <<'PY'
from papyrus.integrations.langchain import PapyrusLoader

docs = PapyrusLoader("report.pdf").load()

for doc in docs[:3]:
    print(doc.metadata["heading_path"], doc.metadata["page"])
    print(doc.page_content[:80])
PY
python - <<'PY'
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.vectorstores import InMemoryVectorStore

from papyrus.integrations.langchain import PapyrusLoader

store = InMemoryVectorStore(DeterministicFakeEmbedding(size=256))
store.add_documents(PapyrusLoader("report.pdf").load())

for hit in store.similarity_search("revenue growth", k=3):
    print(hit.metadata["heading_path"], "p.", hit.metadata["page"])
PY
python - <<'PY'
from pathlib import Path

from papyrus.integrations.langchain import PapyrusLoader

docs = []
for path in sorted(Path("docs").glob("*.*")):
    docs.extend(PapyrusLoader(path).load())
PY
else
  echo "langchain-core not installed; skipping the LangChain snippets"
fi

# ── guides/rag-llamaindex.md ──────────────────────────────────────────
step "rag-llamaindex"
if has llama_index.core; then
python - <<'PY'
from papyrus.integrations.llamaindex import PapyrusReader

docs = PapyrusReader().load_data("report.pdf")

for doc in docs[:3]:
    print(doc.metadata["heading_path"], doc.metadata["page"])
    print(doc.text[:80])
PY
python - <<'PY'
from llama_index.core import SimpleDirectoryReader

from papyrus.integrations.llamaindex import PapyrusReader

reader = SimpleDirectoryReader(
    "docs",
    file_extractor={".pdf": PapyrusReader(), ".docx": PapyrusReader(), ".pptx": PapyrusReader()},
)
docs = reader.load_data()
PY
python - <<'PY'
from papyrus.integrations.llamaindex import PapyrusReader

docs = PapyrusReader().load_data("report.pdf", extra_info={"team": "finance"})
PY
else
  echo "llama-index-core not installed; skipping the LlamaIndex snippets"
fi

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
python -m zipfile -l report-papyrus.zip | grep -q manifest.json
curl -F file=@report.pdf -F include=chunks,manifest http://localhost:8787/v1/convert > include.json
python -c "import json; d = json.load(open('include.json')); assert d['chunks'] and d['manifest']"
curl -F file=@report.pdf http://localhost:8787/v1/chunk > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/inspect > /dev/null
curl -F file=@report.pdf http://localhost:8787/v1/detect > /dev/null
curl http://localhost:8787/v1/formats > /dev/null
curl http://localhost:8787/health > /dev/null
curl -s -D - -o /dev/null -F file=@report.pdf http://localhost:8787/v1/convert | grep -qi '^x-papyrus-pages: [0-9]'
curl -H "X-Request-Id: nightly-job-42" -F file=@report.pdf http://localhost:8787/v1/detect > /dev/null
curl -s -D - -o /dev/null -H "X-Request-Id: nightly-job-42" -F file=@report.pdf http://localhost:8787/v1/detect | grep -qi '^x-request-id: nightly-job-42'

# The error shape the page shows: error, code, detail, request_id.
command curl -s -H "X-Request-Id: nightly-job-43" -F file=@ancient.doc http://localhost:8787/v1/convert > error.json
python -c "
import json
e = json.load(open('error.json'))
assert set(e) == {'error', 'code', 'detail', 'request_id'}, e
assert e['code'] == 'unsupported_format' and e['request_id'] == 'nightly-job-43', e
"

echo
echo "Docs commands: all ran"
