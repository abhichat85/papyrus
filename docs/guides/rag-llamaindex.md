# RAG with LlamaIndex

Read PDFs, Word files, decks and spreadsheets into LlamaIndex as
heading-aware chunks with page citations. Papyrus Core does the conversion,
with no LLM, so the same file always gives the same chunks.

## Read your first file

1. **Install**

   ```sh
   pip install "papyrus-engine[llamaindex] @ git+https://github.com/abhichat85/papyrus"
   ```

   (`pip install "papyrus-engine[llamaindex]"` once it is published.)

2. **Read a file**

   ```python
   from papyrus.integrations.llamaindex import PapyrusReader

   docs = PapyrusReader().load_data("report.pdf")

   for doc in docs[:3]:
       print(doc.metadata["heading_path"], doc.metadata["page"])
       print(doc.text[:80])
   ```

   Each `Document` is one chunk. Its metadata has `source`, `format`, `sha256`,
   `chunk_index`, `heading_path` (the headings joined with ` > `) and `page`.
   `load_data` takes `extra_info` (merged into every document's metadata),
   `chunk_size` (default 1200 characters) and `mode`: `"chunks"` (default) or
   `"document"` for one `Document` holding the whole file.

## Use it with a file extractor

LlamaIndex's directory reader accepts a reader per file extension, so Papyrus
can handle the formats it is good at:

```python
from llama_index.core import SimpleDirectoryReader

from papyrus.integrations.llamaindex import PapyrusReader

reader = SimpleDirectoryReader(
    "docs",
    file_extractor={".pdf": PapyrusReader(), ".docx": PapyrusReader(), ".pptx": PapyrusReader()},
)
docs = reader.load_data()
```

Add the metadata you want to carry:

```python
from papyrus.integrations.llamaindex import PapyrusReader

docs = PapyrusReader().load_data("report.pdf", extra_info={"team": "finance"})
```

An unsupported file raises `PapyrusError`. Scanned pages need local OCR,
which the reader does not run: convert them with `papyrus convert --ocr`
first. See [Formats](../formats.md).

## Read next

- [Integrations](../integrations.md) — the metadata every chunk carries.
- [RAG with LangChain](rag-langchain.md) — the same, for LangChain.
- [Output package](../output.md) — the chunks file, if you would rather index it yourself.
