# RAG with LangChain

Load PDFs, Word files, decks and spreadsheets into LangChain as
heading-aware chunks with page citations. Papyrus Core does the conversion,
with no LLM, so the same file always gives the same chunks.

## Load, index and cite

1. **Install**

   ```sh
   pip install "papyrus-engine[langchain] @ git+https://github.com/abhichat85/papyrus"
   ```

   (`pip install "papyrus-engine[langchain]"` once it is published.)

2. **Load a file**

   ```python
   from papyrus.integrations.langchain import PapyrusLoader

   docs = PapyrusLoader("report.pdf").load()

   for doc in docs[:3]:
       print(doc.metadata["heading_path"], doc.metadata["page"])
       print(doc.page_content[:80])
   ```

   Each `Document` is one chunk. Its metadata has `source`, `format`, `sha256`,
   `chunk_index`, `heading_path` (the headings joined with ` > `) and `page`.
   `PapyrusLoader` takes `chunk_size` (default 1200 characters) and `mode`:
   `"chunks"` (default) or `"document"` for one `Document` holding the whole
   file.

3. **Index and cite**

   Any LangChain vector store works. This one is in memory; swap in your own
   embeddings.

   ```python
   from langchain_core.embeddings import DeterministicFakeEmbedding
   from langchain_core.vectorstores import InMemoryVectorStore

   from papyrus.integrations.langchain import PapyrusLoader

   store = InMemoryVectorStore(DeterministicFakeEmbedding(size=256))
   store.add_documents(PapyrusLoader("report.pdf").load())

   for hit in store.similarity_search("revenue growth", k=3):
       print(hit.metadata["heading_path"], "p.", hit.metadata["page"])
   ```

   `DeterministicFakeEmbedding` is for trying the code without an API key; use a
   real embedding model in production. The citation, heading and page, comes
   from Papyrus, so an answer can point at where it found its facts.

## Many files

```python
from pathlib import Path

from papyrus.integrations.langchain import PapyrusLoader

docs = []
for path in sorted(Path("docs").glob("*.*")):
    docs.extend(PapyrusLoader(path).load())
```

An unsupported file raises `PapyrusError`; catch it per file if you want to
skip and carry on. Scanned pages need local OCR, which the loader does not
run: convert them with `papyrus convert --ocr` first. See
[Formats](../formats.md).

## Read next

- [Integrations](../integrations.md) — the metadata every chunk carries.
- [RAG with LlamaIndex](rag-llamaindex.md) — the same, for LlamaIndex.
- [Output package](../output.md) — the chunks file, if you would rather index it yourself.
