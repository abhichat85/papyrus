"""LangChain loader and LlamaIndex reader: thin wrappers over Chunk."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from papyrus import ConvertOptions, convert
from papyrus.errors import PapyrusError

SAMPLE = Path(__file__).parent / "fixtures" / "sample.docx"


def _legacy_doc(tmp_path: Path) -> Path:
    path = tmp_path / "ancient.doc"
    path.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512)
    return path


def test_importing_papyrus_does_not_import_the_frameworks():
    code = (
        "import sys, papyrus; "
        "bad = [m for m in sys.modules if m.split('.')[0] in ('langchain_core', 'llama_index')]; "
        "assert not bad, bad"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


class TestLangChain:
    @pytest.fixture(autouse=True)
    def _need(self):
        pytest.importorskip("langchain_core")

    def test_chunks_mode(self):
        from papyrus.integrations.langchain import PapyrusLoader

        docs = PapyrusLoader(SAMPLE).load()
        chunks = convert(SAMPLE, ConvertOptions(chunk=True, chunk_size=1200)).chunks
        assert len(docs) >= 1
        assert len(docs) == len(chunks)
        for doc, chunk in zip(docs, chunks, strict=True):
            assert doc.page_content == chunk.text
            assert isinstance(doc.metadata["heading_path"], str)
            assert doc.metadata["heading_path"] == " > ".join(chunk.heading_path)
            assert doc.metadata["chunk_index"] == chunk.index
            assert doc.metadata["source"] == str(SAMPLE)
            assert doc.metadata["page"] == (chunk.pages[0] if chunk.pages else None)

    def test_document_mode(self):
        from papyrus.integrations.langchain import PapyrusLoader

        docs = PapyrusLoader(SAMPLE, mode="document").load()
        assert len(docs) == 1
        assert docs[0].page_content == convert(SAMPLE).markdown
        assert {"source", "format", "sha256", "title"} <= set(docs[0].metadata)

    def test_error_propagates(self, tmp_path):
        from papyrus.integrations.langchain import PapyrusLoader

        with pytest.raises(PapyrusError):
            PapyrusLoader(_legacy_doc(tmp_path)).load()


class TestLlamaIndex:
    @pytest.fixture(autouse=True)
    def _need(self):
        pytest.importorskip("llama_index.core")

    def test_chunks_mode(self):
        from papyrus.integrations.llamaindex import PapyrusReader

        docs = PapyrusReader().load_data(SAMPLE)
        chunks = convert(SAMPLE, ConvertOptions(chunk=True, chunk_size=1200)).chunks
        assert len(docs) >= 1
        assert len(docs) == len(chunks)
        for doc, chunk in zip(docs, chunks, strict=True):
            assert doc.text == chunk.text
            assert isinstance(doc.metadata["heading_path"], str)
            assert doc.metadata["chunk_index"] == chunk.index

    def test_extra_info_is_merged(self):
        from papyrus.integrations.llamaindex import PapyrusReader

        docs = PapyrusReader().load_data(SAMPLE, extra_info={"team": "docs"})
        assert all(d.metadata["team"] == "docs" for d in docs)

    def test_document_mode(self):
        from papyrus.integrations.llamaindex import PapyrusReader

        docs = PapyrusReader().load_data(SAMPLE, mode="document")
        assert len(docs) == 1
        assert docs[0].text == convert(SAMPLE).markdown
        assert {"source", "format", "sha256", "title"} <= set(docs[0].metadata)

    def test_error_propagates(self, tmp_path):
        from papyrus.integrations.llamaindex import PapyrusReader

        with pytest.raises(PapyrusError):
            PapyrusReader().load_data(_legacy_doc(tmp_path))


@pytest.mark.parametrize("module", ["langchain", "llamaindex"])
def test_missing_extra_names_the_install_command(module):
    extra = module
    blocker = "langchain_core" if module == "langchain" else "llama_index"
    code = f"import sys; sys.modules['{blocker}'] = None; import papyrus.integrations.{module}"
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode != 0
    assert f'pip install "papyrus-engine[{extra}]"' in proc.stderr
