"""Convert every document in a corpus with one tool, timing each file.

    python bench/convert_all.py <tool> <corpus-dir> <out-dir>

<tool> is one of: papyrus, markitdown, docling, marker-fast,
marker-balanced, mineru. Run it with an interpreter that has the tool
installed (each tool in its own venv, from bench/requirements/). Writes
<out-dir>/<tool>/<name>.md and <out-dir>/<tool>/results.json.

Each tool is loaded once and warmed up on a small file that is not timed,
so a tool that loads models is not charged for loading them on every
document. Each document gets a time limit; a tool that runs past it is
recorded as a timeout, not a crash. A format a tool does not accept is
recorded as "n/a" and not attempted. results.json is rewritten after every
file, so a run that is killed part-way still leaves what it finished; a
tool that fails to load still writes a results.json listing every file.
"""

from __future__ import annotations

import atexit
import contextlib
import json
import os
import platform
import signal
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

TIME_LIMIT_S = 300

TOOLS = ("papyrus", "markitdown", "docling", "marker-fast", "marker-balanced", "mineru")

#: The installed distribution each tool's version is read from.
DISTRIBUTION = {
    "papyrus": "papyrus-engine",
    "markitdown": "markitdown",
    "docling": "docling",
    "marker-fast": "marker-pdf",
    "marker-balanced": "marker-pdf",
    "mineru": "mineru",
}

#: The mode each tool runs in, where it has one. Marker's mode is its own
#: `mode` setting (the CLI's --mode); MinerU's is its parsing tier.
MODES = {"marker-fast": "fast", "marker-balanced": "balanced", "mineru": "basic"}

_IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp"}

#: What each tool says it accepts (None: try everything). Marker converts
#: PDF, images, DOCX, PPTX, XLSX, HTML and EPUB (marker-pdf[full]); MinerU's
#: basic tier parses PDFs and images (Office and HTML go through its flash
#: tier only, which is a different mode).
ACCEPTS: dict[str, set[str] | None] = {
    "papyrus": None,
    "markitdown": None,
    "docling": None,
    "marker-fast": {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".epub"} | _IMAGES,
    "marker-balanced": {".pdf", ".docx", ".pptx", ".xlsx", ".html", ".htm", ".epub"} | _IMAGES,
    "mineru": {".pdf"} | _IMAGES,
}

#: The warm-up file's type: the smallest Word file, as before, except for
#: the PDF tools, which are warmed up on the smallest PDF.
WARM_SUFFIX = {"marker-fast": ".pdf", "marker-balanced": ".pdf", "mineru": ".pdf"}


class Timeout(BaseException):
    """Past the time limit. A BaseException, so a tool's `except Exception` can't swallow it."""


def _alarm(signum, frame):  # pragma: no cover - signal handler
    raise Timeout()


def accepts(tool: str, path: Path) -> bool:
    suffixes = ACCEPTS[tool]
    return suffixes is None or path.suffix.lower() in suffixes


def _papyrus() -> Callable[[Path], str]:
    from papyrus import convert

    return lambda path: convert(path).markdown


def _markitdown() -> Callable[[Path], str]:
    from markitdown import MarkItDown

    engine = MarkItDown()
    return lambda path: engine.convert(str(path)).text_content


def _docling() -> Callable[[Path], str]:
    from docling.document_converter import DocumentConverter

    engine = DocumentConverter()
    return lambda path: engine.convert(str(path)).document.export_to_markdown()


def _marker(mode: str) -> Callable[[Path], str]:
    from marker.config.parser import ConfigParser
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered

    # The same settings as `marker_single --mode <mode> --output_format markdown`.
    # No --use_llm: that pass sends pages to a hosted LLM, which is not this method.
    parser = ConfigParser({"mode": mode, "output_format": "markdown"})
    models = create_model_dict()
    with contextlib.suppress(Exception):
        from marker.models import shutdown_models

        atexit.register(shutdown_models, models)  # stops the local VLM server balanced mode starts
    converter = PdfConverter(
        config=parser.generate_config_dict(),
        artifact_dict=models,
        processor_list=parser.get_processors(),
        renderer=parser.get_renderer(),
        llm_service=parser.get_llm_service(),
    )

    def run(path: Path) -> str:
        text, _, _ = text_from_rendered(converter(str(path)))
        return text

    return run


def _mineru() -> Callable[[Path], str]:
    from mineru.parser import MinerUParser

    parser = MinerUParser(tier=MODES["mineru"])

    def run(path: Path) -> str:
        markdown = parser.parse(str(path)).markdown
        return markdown() if callable(markdown) else markdown

    return run


LOADERS: dict[str, Callable[[], Callable[[Path], str]]] = {
    "papyrus": _papyrus,
    "markitdown": _markitdown,
    "docling": _docling,
    "marker-fast": lambda: _marker("fast"),
    "marker-balanced": lambda: _marker("balanced"),
    "mineru": _mineru,
}


def load(tool: str) -> Callable[[Path], str]:
    if tool not in LOADERS:
        raise SystemExit(f"unknown tool {tool!r}; one of {', '.join(TOOLS)}")
    return LOADERS[tool]()


def runner() -> dict:
    """The machine this ran on: CPU model, cores, memory, OS."""
    cpu = platform.processor() or platform.machine()
    memory_gb = None
    with contextlib.suppress(OSError):
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    with contextlib.suppress(OSError, ValueError, IndexError):
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                memory_gb = round(int(line.split()[1]) / 1024 / 1024, 1)
                break
    return {
        "cpu": cpu or "unknown",
        "cores": os.cpu_count() or 1,
        "memory_gb": memory_gb,
        "os": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
    }


def main() -> int:
    if len(sys.argv) != 4 or sys.argv[1] not in TOOLS:
        print(__doc__)
        return 2
    tool, corpus, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]) / sys.argv[1]
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in corpus.iterdir() if p.is_file())
    taken = [p for p in files if accepts(tool, p)]

    state = {
        "tool": tool,
        "version": None,
        "mode": MODES.get(tool),
        "time_limit_s": TIME_LIMIT_S,
        "runner": runner(),
        "commit": os.environ.get("GITHUB_SHA"),
        "load_error": None,
        "complete": False,
        "files": [],
    }

    def save() -> None:
        (out / "results.json").write_text(json.dumps(state, indent=2))

    try:
        state["version"] = _version(tool)
    except Exception:
        state["version"] = None
    try:
        run = load(tool)
    except Exception as exc:
        run = None
        state["load_error"] = f"{type(exc).__name__}: {str(exc)[:300]}"
        (out / "load.error.txt").write_text(traceback.format_exc())
        print(f"{tool} failed to load: {state['load_error']}")
    save()

    signal.signal(signal.SIGALRM, _alarm)
    if run is not None and taken:
        suffix = WARM_SUFFIX.get(tool, ".docx")
        candidates = [p for p in taken if p.suffix.lower() == suffix] or taken
        warm = min(candidates, key=lambda p: p.stat().st_size)
        signal.alarm(TIME_LIMIT_S)
        try:
            run(warm)
        except (Exception, Timeout):
            pass
        finally:
            signal.alarm(0)

    for path in files:
        record: dict = {"name": path.name, "ok": False, "status": "error", "seconds": None, "error": None}
        if not accepts(tool, path):
            record.update(status="n/a", error="format not accepted by this tool")
        elif run is None:
            record["error"] = f"tool failed to load: {state['load_error']}"
        else:
            _convert(run, path, out, record)
        if record["status"] != "n/a":
            mark = "ok " if record["ok"] else "ERR"
            secs = record["seconds"] or 0
            print(f"{tool:<16} {mark} {secs:7.2f}s  {path.name}  {record['error'] or ''}", flush=True)
        state["files"].append(record)
        save()

    state["complete"] = True
    save()
    return 1 if run is None else 0


def _convert(run: Callable[[Path], str], path: Path, out: Path, record: dict) -> None:
    start = time.perf_counter()
    signal.alarm(TIME_LIMIT_S)
    try:
        markdown = run(path) or ""
        elapsed = time.perf_counter() - start
        if elapsed > TIME_LIMIT_S:
            # The tool caught the alarm and carried on; it still ran too long.
            raise Timeout()
        record["seconds"] = round(elapsed, 3)
        record["ok"] = bool(markdown.strip())
        record["status"] = "ok" if record["ok"] else "error"
        if not record["ok"]:
            record["error"] = "empty output"
        (out / f"{path.name}.md").write_text(markdown)
    except Timeout:
        record.update(status="timeout", seconds=None, error=f"timeout after {TIME_LIMIT_S}s")
    except Exception as exc:
        record["seconds"] = round(time.perf_counter() - start, 3)
        record["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
        (out / f"{path.name}.error.txt").write_text(traceback.format_exc())
    finally:
        signal.alarm(0)


def _version(tool: str) -> str:
    from importlib.metadata import version

    return version(DISTRIBUTION[tool])


if __name__ == "__main__":
    raise SystemExit(main())
