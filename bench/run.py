"""Convert every document in a corpus directory and report how it went.

    python bench/run.py <corpus-dir> <out-dir>

Writes <out-dir>/<name>.md for each document and prints one row per file:
time, output size, structure found, warnings and any error. It does not
judge quality; read the Markdown for that.
"""

from __future__ import annotations

import sys
import time
import traceback
from collections import Counter
from pathlib import Path

from papyrus import ConvertOptions, convert


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    corpus, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    errors = 0
    print(f"{'document':<52} {'secs':>6} {'words':>7}  structure / problems")
    for path in sorted(p for p in corpus.iterdir() if p.is_file()):
        start = time.perf_counter()
        try:
            result = convert(path, ConvertOptions())
        except Exception as exc:
            errors += 1
            kind = type(exc).__name__
            print(f"{path.name[:52]:<52} {time.perf_counter() - start:6.2f} {'-':>7}  ERROR {kind}: {exc}")
            (out / f"{path.name}.error.txt").write_text(traceback.format_exc())
            continue
        elapsed = time.perf_counter() - start
        (out / f"{path.name}.md").write_text(result.markdown)
        counts = Counter(b.type for b in result.document.blocks)
        shape = " ".join(f"{k}={v}" for k, v in sorted(counts.items()) if k != "page_break")
        warnings = result.document.warnings
        note = f"  WARN {len(warnings)}: {warnings[0][:60]}" if warnings else ""
        print(f"{path.name[:52]:<52} {elapsed:6.2f} {result.document.word_count:>7}  {shape}{note}")
    print(f"\n{errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
