"""LlamaIndex reader: `pip install "papyrus-engine[llamaindex]"`."""

from __future__ import annotations

from pathlib import Path

try:
    from llama_index.core.readers.base import BaseReader
    from llama_index.core.schema import Document
except ImportError as exc:  # pragma: no cover - exercised in a subprocess
    raise ImportError(
        'papyrus.integrations.llamaindex needs LlamaIndex: pip install "papyrus-engine[llamaindex]"'
    ) from exc

from papyrus.integrations import Mode, records


class PapyrusReader(BaseReader):
    """Read any document Papyrus can convert as LlamaIndex `Document`s."""

    def load_data(
        self,
        file: str | Path,
        extra_info: dict | None = None,
        *,
        chunk_size: int = 1200,
        mode: Mode = "chunks",
    ) -> list[Document]:
        return [
            Document(text=text, metadata={**metadata, **(extra_info or {})})
            for text, metadata in records(file, chunk_size, mode)
        ]
