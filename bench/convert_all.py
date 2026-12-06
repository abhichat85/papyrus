"""Convert every document in a corpus with one tool, timing each file.

    python bench/convert_all.py <tool> <corpus-dir> <out-dir>

<tool> is one of: papyrus, markitdown, docling, marker-fast,
marker-balanced, mineru. Run it with an interpreter that has the tool
installed (each tool in its own venv, from bench/requirements/). Writes
<out-dir>/<tool>/<name>.md and <out-dir>/<tool>/results.json.

The tool runs in a worker process that loads it once and converts the
files this process sends it, one at a time. Each tool is warmed up on a
small file that is not timed, so a tool that loads models is not charged
for loading them on every document.

Each document gets a time limit, enforced twice: an alarm inside the
worker, and, for a tool stuck in native code where the alarm can't reach,
this process killing the worker after the limit plus a grace period. Either
way the document is a timeout, the worker is restarted (reloading the tool,
untimed) and the run goes on. A worker that dies mid-document (a segfault,
the OOM killer, a stray exit) fails that document and is restarted too.

A format a tool does not accept is recorded as "n/a" and not attempted.
results.json is rewritten before and after every file, naming the file in
progress, so a run killed part-way still leaves what it finished and the
file it was stuck on. A tool that fails or times out while loading still
writes a results.json listing every file as failed.
"""

from __future__ import annotations

import contextlib
import json
import multiprocessing
import os
import platform
import signal
import subprocess
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

TIME_LIMIT_S = 300
#: Loading a tool (models into memory; weights are downloaded beforehand) gets this long.
LOAD_LIMIT_S = 1200
#: How long past a limit this process waits before killing the worker.
GRACE_S = 30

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


#: Run by the worker before it exits cleanly (e.g. stopping a local inference server).
_CLEANUP: list[Callable[[], object]] = []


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

        # Stops the local VLM server balanced mode starts, when the worker exits.
        _CLEANUP.append(lambda: shutdown_models(models))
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


def _describe(exc: BaseException) -> str:
    if isinstance(exc, SystemExit):
        return f"SystemExit: exit code {exc.code}"
    return f"{type(exc).__name__}: {str(exc)[:200]}"


def _origin(exc: BaseException) -> dict:
    """Where an exception was raised, so a harness bug is never published as a tool failure.

    `where` is the innermost frame (`dir/file.py:line in func`); `trace` is the last
    three frames. `harness` is True when that innermost frame is in this file. It looks
    only at the innermost frame: a harness frame further out (our loader calling into
    the tool, which then raises) counts as the tool's. For a Timeout, the alarm
    handler's own frame is skipped, so `where` is the code the alarm interrupted.
    """
    frames = list(traceback.extract_tb(exc.__traceback__))
    while frames and frames[-1].name == "_alarm":
        frames.pop()
    if not frames:
        return {"where": "timeout" if isinstance(exc, Timeout) else None, "harness": False, "trace": ""}
    last = frames[-1]
    parts = Path(last.filename).parts
    where = f"{'/'.join(parts[-2:])}:{last.lineno} in {last.name}"
    trace = " <- ".join(f"{Path(f.filename).name}:{f.lineno} in {f.name}" for f in reversed(frames[-3:]))
    return {
        "where": where,
        "harness": Path(last.filename).resolve() == Path(__file__).resolve(),
        "trace": trace[:600],
    }


# ── the worker process ───────────────────────────────────────────────


def _worker(tool: str, conn, out: str) -> None:
    """Load the tool, then convert each path sent until told to stop."""
    with contextlib.suppress(OSError):
        os.setpgrp()  # its own process group, so a kill takes any server it started with it
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(LOAD_LIMIT_S)
    try:
        run = load(tool)
        signal.alarm(0)
    except Timeout as exc:
        conn.send(("load_error", f"load timed out after {LOAD_LIMIT_S}s", "", _origin(exc)))
        return
    except (Exception, SystemExit) as exc:
        signal.alarm(0)
        conn.send(("load_error", _describe(exc), traceback.format_exc(), _origin(exc)))
        return
    conn.send(("loaded", None, None))
    while True:
        try:
            job = conn.recv()
        except (EOFError, OSError):
            return
        if job is None:
            for cleanup in _CLEANUP:
                with contextlib.suppress(Exception):
                    cleanup()
            return
        kind, name = job
        path = Path(name)
        if kind == "warm":
            signal.alarm(TIME_LIMIT_S)
            try:
                run(path)
            except (Exception, SystemExit, Timeout):
                pass
            finally:
                signal.alarm(0)
            conn.send(("warmed", None, None))
        else:
            record: dict = {"name": path.name, "ok": False, "status": "error", "seconds": None, "error": None}
            _convert(run, path, Path(out), record)
            conn.send(("done", record, None))


def descendants(pid: int) -> set[int]:
    """Every live descendant of `pid`, whatever session or process group it is in.

    A server the tool starts with `setsid` or `start_new_session=True` (Marker's
    llama-server) is outside the worker's process group, so `killpg` misses it;
    the parent links still reach it while the worker is alive.
    """
    try:
        listing = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, timeout=10, check=False
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    children: dict[int, list[int]] = {}
    for line in listing.splitlines():
        parts = line.split()
        if len(parts) == 2 and all(part.isdigit() for part in parts):
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found: set[int] = set()
    pending = [pid]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in found:
                found.add(child)
                pending.append(child)
    return found


def _kill_pids(pids: set[int]) -> None:
    for pid in pids:
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGKILL)


class Worker:
    """A worker process and its end of the pipe."""

    def __init__(self, tool: str, out: Path):
        context = multiprocessing.get_context("fork")
        self.conn, child = context.Pipe()
        self.process = context.Process(target=_worker, args=(tool, child, str(out)))
        self.process.start()
        child.close()
        #: Descendants seen so far (any session), so they can still be killed after the worker dies.
        self.family: set[int] = set()

    def _note_family(self) -> None:
        if self.process.is_alive():
            self.family |= descendants(self.process.pid)

    def send(self, message) -> bool:
        try:
            self.conn.send(message)
            return True
        except (OSError, EOFError):
            return False

    def wait(self, limit: float) -> tuple[str, object]:
        """("ok", message), ("timeout", None) or ("died", exit code)."""
        if self.conn.poll(limit):
            try:
                message = self.conn.recv()
                self._note_family()
                return "ok", message
            except (EOFError, OSError):
                pass
        elif self.process.is_alive():
            return "timeout", None
        self.process.join(10)
        return "died", self.process.exitcode

    def _kill_family(self) -> None:
        self._note_family()
        _kill_pids(self.family)

    def kill(self) -> None:
        self._kill_family()
        with contextlib.suppress(OSError):
            os.killpg(self.process.pid, signal.SIGKILL)
        with contextlib.suppress(Exception):
            self.process.kill()
        self.process.join(10)
        self.conn.close()

    def stop(self) -> None:
        if self.send(None):
            self.process.join(60)
        if self.process.is_alive():
            self.kill()
        else:
            _kill_pids(self.family)  # a server it started in its own session
            with contextlib.suppress(OSError):
                os.killpg(self.process.pid, signal.SIGKILL)  # anything it left in its group
            self.conn.close()


def start(tool: str, out: Path) -> tuple[Worker | None, str | None, dict | None]:
    """A loaded worker, or None and why it isn't one (and, for an exception, where it was raised)."""
    worker = Worker(tool, out)
    status, message = worker.wait(LOAD_LIMIT_S + GRACE_S)
    if status == "ok" and message[0] == "loaded":
        return worker, None, None
    if status == "ok":
        _, error, trace = message[:3]
        if trace:
            (out / "load.error.txt").write_text(trace)
        worker.stop()
        return None, error, (message[3] if len(message) > 3 else None)
    if status == "timeout":
        worker.kill()
        return None, f"load timed out: worker killed after {LOAD_LIMIT_S + GRACE_S}s", None
    return None, f"worker exited with code {message} while loading", None


def convert_in(worker: Worker, path: Path) -> tuple[dict, bool]:
    """Convert one file in the worker: (record, whether the worker is still usable)."""
    record: dict = {"name": path.name, "ok": False, "status": "error", "seconds": None, "error": None}
    start_time = time.perf_counter()
    if worker.send(("convert", str(path))):
        status, message = worker.wait(TIME_LIMIT_S + GRACE_S)
    else:
        status, message = "died", worker.process.exitcode
    if status == "ok":
        return message[1], True
    if status == "timeout":
        record.update(
            status="timeout",
            error=f"timeout: worker killed after {TIME_LIMIT_S + GRACE_S}s (stuck past the alarm)",
        )
    else:
        record["seconds"] = round(time.perf_counter() - start_time, 3)
        record["error"] = f"worker crashed (exit code {message})"
    return record, False


# ── a run ────────────────────────────────────────────────────────────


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
        "restarts": 0,
        "in_progress": None,
        "complete": False,
        "files": [],
    }

    def save() -> None:
        (out / "results.json").write_text(json.dumps(state, indent=2))

    with contextlib.suppress(Exception):
        state["version"] = _version(tool)
    worker, state["load_error"], load_origin = start(tool, out) if taken else (None, None, None)
    if load_origin:
        state["load_error_where"] = load_origin["where"]
        state["load_error_harness"] = load_origin["harness"]
        state["load_error_trace"] = load_origin["trace"]
    if state["load_error"]:
        print(f"{tool} failed to load: {state['load_error']}", flush=True)
    save()

    restart_error = None
    restart_origin: dict | None = None

    def restart() -> None:
        nonlocal worker, restart_error, restart_origin
        state["restarts"] += 1
        worker, restart_error, restart_origin = start(tool, out)

    try:
        if worker is not None:
            suffix = WARM_SUFFIX.get(tool, ".docx")
            candidates = [p for p in taken if p.suffix.lower() == suffix] or taken
            warm = min(candidates, key=lambda p: p.stat().st_size)
            status = worker.wait(TIME_LIMIT_S + GRACE_S)[0] if worker.send(("warm", str(warm))) else "died"
            if status != "ok":
                worker.kill()
                restart()

        for path in files:
            record: dict = {"name": path.name, "ok": False, "status": "error", "seconds": None, "error": None}
            if not accepts(tool, path):
                record.update(status="n/a", error="format not accepted by this tool")
            elif state["load_error"]:
                record["error"] = f"tool failed to load: {state['load_error']}"
            elif worker is None:
                record["error"] = f"worker could not be restarted: {restart_error}"
                record.update(restart_origin or {})
            else:
                state["in_progress"] = path.name
                save()
                record, usable = convert_in(worker, path)
                if not usable:
                    worker.kill()
                    restart()
            if record["status"] != "n/a":
                mark = "ok " if record["ok"] else "ERR"
                secs = record["seconds"] or 0
                print(f"{tool:<16} {mark} {secs:7.2f}s  {path.name}  {record['error'] or ''}", flush=True)
            state["in_progress"] = None
            state["files"].append(record)
            save()
    finally:
        if worker is not None:
            worker.stop()

    state["complete"] = True
    save()
    return 1 if state["load_error"] else 0


def _convert(run: Callable[[Path], str], path: Path, out: Path, record: dict) -> None:
    """Convert one file in the worker, under the in-process alarm."""
    start_time = time.perf_counter()
    signal.alarm(TIME_LIMIT_S)
    try:
        markdown = run(path) or ""
        elapsed = time.perf_counter() - start_time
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
    except (Exception, SystemExit) as exc:
        record["seconds"] = round(time.perf_counter() - start_time, 3)
        record["error"] = _describe(exc)
        record.update(_origin(exc))
        (out / f"{path.name}.error.txt").write_text(traceback.format_exc())
    finally:
        signal.alarm(0)


def _version(tool: str) -> str:
    from importlib.metadata import version

    return version(DISTRIBUTION[tool])


if __name__ == "__main__":
    raise SystemExit(main())
