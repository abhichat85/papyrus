"""Profile conversion of long, report-style PDFs.

    python bench/profile_pdf.py [--pages 10,50,100,250,500]
    python bench/profile_pdf.py --pages 10,40 --url https://ENGINE --key-env NAME

Locally, each size runs in a fresh subprocess (so max RSS is that run's own
peak, not a high-water mark inherited from a larger earlier run) and the
script records seconds per page, the `tracemalloc` peak (Python allocations)
and max RSS (whole process, including PyMuPDF's C allocations). Timing and
tracemalloc are measured in separate passes, because tracemalloc slows the
conversion several-fold.

With --url it posts each file to URL/v1/convert (`response_format=markdown`)
and records wall-clock seconds per page. The API key is read from the
environment variable named by --key-env (never from a flag) and sent in the
`x-papyrus-key` header.

It prints a Markdown table. Files are generated in a temp directory by
`bench/make_long_pdf.py`; one conversion runs at a time.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_long_pdf import build

DEFAULT_PAGES = "10,50,100,250,500"


def _max_rss_mb() -> float:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS reports bytes, Linux kilobytes.
    return rss / (1024 * 1024) if sys.platform == "darwin" else rss / 1024


def _local_one(pdf: Path) -> dict:
    """Run in a fresh process: time one conversion, then measure its memory."""
    from papyrus import ConvertOptions, convert

    options = ConvertOptions()
    start = time.perf_counter()
    result = convert(pdf, options)
    seconds = time.perf_counter() - start
    words = len(result.markdown.split())
    del result
    tracemalloc.start()
    convert(pdf, options)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "seconds": seconds,
        "tracemalloc_mb": peak / (1024 * 1024),
        "rss_mb": _max_rss_mb(),
        "words": words,
    }


def _run_local(pdf: Path) -> dict:
    out = subprocess.run(
        [sys.executable, __file__, "--worker", str(pdf)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout.strip().splitlines()[-1])


def _run_remote(pdf: Path, url: str, key: str) -> dict:
    """Time one POST /v1/convert. An empty `key` (no --key-env) sends no key header."""
    import httpx

    start = time.perf_counter()
    with pdf.open("rb") as handle:
        response = httpx.post(
            url.rstrip("/") + "/v1/convert",
            files={"file": (pdf.name, handle, "application/pdf")},
            data={"response_format": "markdown"},
            headers={"x-papyrus-key": key} if key else {},
            timeout=600,
        )
    seconds = time.perf_counter() - start
    response.raise_for_status()
    return {
        "seconds": seconds,
        "status": response.status_code,
        "billed_pages": response.headers.get("X-Papyrus-Pages", "?"),
        "words": len(response.text.split()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--pages", default=DEFAULT_PAGES, help="comma-separated page counts")
    parser.add_argument("--url", help="deployed engine base URL; time /v1/convert instead of local")
    parser.add_argument("--key-env", help="NAME of the environment variable holding the API key")
    parser.add_argument("--worker", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.worker:
        print(json.dumps(_local_one(Path(args.worker))))
        return 0

    key = ""
    if args.key_env:
        key = os.environ.get(args.key_env, "")
        if not key:
            print(f"environment variable {args.key_env} is empty or unset", file=sys.stderr)
            return 2

    sizes = [int(p) for p in args.pages.split(",") if p.strip()]
    rows = []
    with tempfile.TemporaryDirectory(prefix="papyrus-profile-") as tmp:
        for pages in sizes:
            pdf = Path(tmp) / f"long-{pages}.pdf"
            build(pdf, pages=pages)
            size_mb = pdf.stat().st_size / (1024 * 1024)
            print(f"profiling {pages} pages ...", file=sys.stderr, flush=True)
            if args.url:
                r = _run_remote(pdf, args.url, key)
                rows.append(
                    f"| {pages} | {size_mb:.2f} | {r['seconds']:.2f} | "
                    f"{r['seconds'] / pages * 1000:.0f} | {r['billed_pages']} | {r['words']} |"
                )
            else:
                r = _run_local(pdf)
                rows.append(
                    f"| {pages} | {size_mb:.2f} | {r['seconds']:.2f} | "
                    f"{r['seconds'] / pages * 1000:.0f} | {r['tracemalloc_mb']:.1f} | "
                    f"{r['rss_mb']:.0f} | {r['words']} |"
                )

    if args.url:
        print("| pages | PDF MB | seconds | ms/page | billed pages | words |")
        print("|---:|---:|---:|---:|---:|---:|")
    else:
        print("| pages | PDF MB | seconds | ms/page | tracemalloc peak MB | max RSS MB | words |")
        print("|---:|---:|---:|---:|---:|---:|---:|")
    print("\n".join(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
