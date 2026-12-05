#!/usr/bin/env bash
# Run the Python snippets in the LangChain and LlamaIndex guides.
#
# tests/test_docs.py requires every ```python fence in docs/ to appear whole
# in this script or in scripts/doc_commands.sh. These need the extras, so CI
# runs this in the `integrations` job, which installs them. There is no skip
# logic: without the extras it fails.
#
#   bash scripts/doc_integration_snippets.sh   # needs papyrus-engine[langchain,llamaindex]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIXTURES="$ROOT/tests/fixtures"
[ -f "$FIXTURES/sample.pdf" ] || python "$ROOT/tests/make_fixtures.py"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
cd "$WORK"

cp "$FIXTURES/sample.pdf" report.pdf
mkdir -p docs
cp "$FIXTURES/sample.docx" "$FIXTURES/sample.md" docs/

step() { printf '\n==> %s\n' "$*"; }

# ── guides/rag-langchain.md ───────────────────────────────────────────
step "rag-langchain"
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

# ── guides/rag-llamaindex.md ──────────────────────────────────────────
step "rag-llamaindex"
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

echo
echo "Docs integration snippets: all ran"
