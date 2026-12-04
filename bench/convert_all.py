"""Convert every document in a corpus with one tool, timing each file.

    python bench/convert_all.py <papyrus|markitdown|docling> <corpus-dir> <out-dir>

Run it with an interpreter that has the tool installed (Papyrus from the
project venv; MarkItDown and Docling from their own). Writes
<out-dir>/<tool>/<name>.md and <out-dir>/<tool>/results.json.

Each tool is loaded once and warmed up on a small file that is not timed,
so a tool that loads models is not charged for loading them on every
document. Each document gets a time limit; a tool that runs past it is
recorded as a timeout, not a crash.
"""

from __future__ import annotations

import contextlib
import json
import signal
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

TIME_LIMIT_S = 300


class Timeout(Exception):
    pass


def _alarm(signum, frame):  # pragma: no cover - signal handler
    raise Timeout()


def load(tool: str) -> Callable[[Path], str]:
    if tool == "papyrus":
        from papyrus import convert

        return lambda path: convert(path).markdown
    if tool == "markitdown":
        from markitdown import MarkItDown

        engine = MarkItDown()
        return lambda path: engine.convert(str(path)).text_content
    if tool == "docling":
        from docling.document_converter import DocumentConverter

        engine = DocumentConverter()
        return lambda path: engine.convert(str(path)).document.export_to_markdown()
    raise SystemExit(f"unknown tool {tool!r}")


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    tool, corpus, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]) / sys.argv[1]
    out.mkdir(parents=True, exist_ok=True)
    run = load(tool)
    version = _version(tool)

    files = sorted(p for p in corpus.iterdir() if p.is_file())
    warm = min(files, key=lambda p: p.stat().st_size if p.suffix == ".docx" else 1 << 60)
    with contextlib.suppress(Exception):
        run(warm)

    signal.signal(signal.SIGALRM, _alarm)
    results = []
    for path in files:
        record: dict = {"name": path.name, "ok": False, "seconds": None, "error": None}
        start = time.perf_counter()
        signal.alarm(TIME_LIMIT_S)
        try:
            markdown = run(path) or ""
            record["seconds"] = round(time.perf_counter() - start, 3)
            record["ok"] = bool(markdown.strip())
            if not record["ok"]:
                record["error"] = "empty output"
            (out / f"{path.name}.md").write_text(markdown)
        except Timeout:
            record["error"] = f"timeout after {TIME_LIMIT_S}s"
        except Exception as exc:
            record["seconds"] = round(time.perf_counter() - start, 3)
            record["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            (out / f"{path.name}.error.txt").write_text(traceback.format_exc())
        finally:
            signal.alarm(0)
        status = "ok " if record["ok"] else "ERR"
        print(f"{tool:<10} {status} {record['seconds'] or 0:7.2f}s  {path.name}  {record['error'] or ''}")
        results.append(record)

    (out / "results.json").write_text(
        json.dumps({"tool": tool, "version": version, "files": results}, indent=2)
    )
    return 0


def _version(tool: str) -> str:
    from importlib.metadata import version

    return version({"papyrus": "papyrus-engine"}.get(tool, tool))


if __name__ == "__main__":
    raise SystemExit(main())
