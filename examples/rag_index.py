"""A tiny retrieval index over Papyrus chunks, with citations.

    python examples/rag_index.py CHUNKS_JSONL QUERY

Pure-Python BM25 over the `.chunks.jsonl` that `papyrus convert --chunk`
(or `ConversionResult.write`) produces. It prints the top three chunks with
their `heading_path` and `page`, which is what a RAG answer needs in order
to cite its source. Swap in a vector store when you outgrow it.
"""

from __future__ import annotations

import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

K1, B = 1.5, 0.75


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def rank(chunks: list[dict], query: str) -> list[tuple[float, dict]]:
    docs = [Counter(tokens(" ".join(c["heading_path"]) + " " + c["text"])) for c in chunks]
    lengths = [sum(d.values()) for d in docs]
    avg = (sum(lengths) / len(docs)) or 1.0
    scored = []
    for chunk, doc, length in zip(chunks, docs, lengths, strict=True):
        score = 0.0
        for term in set(tokens(query)):
            tf = doc.get(term, 0)
            if not tf:
                continue
            df = sum(1 for d in docs if term in d)
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avg))
        scored.append((score, chunk))
    return sorted((s for s in scored if s[0] > 0), key=lambda s: -s[0])


def page_label(pages: list[int]) -> str:
    if not pages:
        return "n/a"
    return str(pages[0]) if len(pages) == 1 else f"{pages[0]}-{pages[-1]}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    lines = Path(argv[0]).read_text(encoding="utf-8").splitlines()
    chunks = [json.loads(line) for line in lines if line.strip()]
    hits = rank(chunks, argv[1])[:3]
    if not hits:
        print("no matching chunks")
        return 0
    for place, (score, chunk) in enumerate(hits, 1):
        snippet = " ".join(chunk["text"].split())[:200]
        print(f"#{place}  score {score:.2f}")
        print(f"  heading_path: {' > '.join(chunk['heading_path']) or '(none)'}")
        print(f"  page: {page_label(chunk.get('pages', []))}")
        print(f"  {snippet}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
