"""LangChain document loader: `pip install "papyrus-engine[langchain]"`."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

try:
    from langchain_core.document_loaders import BaseLoader
    from langchain_core.documents import Document
except ImportError as exc:  # pragma: no cover - exercised in a subprocess
    raise ImportError(
        'papyrus.integrations.langchain needs LangChain: pip install "papyrus-engine[langchain]"'
    ) from exc

from papyrus.integrations import Mode, records


class PapyrusLoader(BaseLoader):
    """Load any document Papyrus can convert as LangChain `Document`s."""

    def __init__(self, file_path: str | Path, *, chunk_size: int = 1200, mode: Mode = "chunks") -> None:
        self.file_path = file_path
        self.chunk_size = chunk_size
        self.mode = mode

    def lazy_load(self) -> Iterator[Document]:
        for text, metadata in records(self.file_path, self.chunk_size, self.mode):
            yield Document(page_content=text, metadata=metadata)
