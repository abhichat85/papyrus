#!/usr/bin/env python3
"""Check every code cite in docs/privacy-evidence.md against the real files.

    python scripts/check_privacy_evidence.py [EVIDENCE.md] [--root DIR]

A cite is `path:line`, `path:start-end` or a comma list of those. A bare
`:line` or `:start-end` in backticks continues the last path on the same row.
Each cite must name an existing file and lines inside its length. When a cite
is followed by a quoted identifier, like `path:73` (`request.formData()`), the
identifier must appear in the cited lines. Exits 1, listing each bad cite.

Cites into node_modules are verified only where node_modules is installed;
elsewhere (CI's engine job runs no npm install) they are skipped, with a note.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "docs" / "privacy-evidence.md"

SPEC = r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*"
PATH = r"[^\s`():,]+\.[A-Za-z0-9]+"
CITE = re.compile(
    rf"(?P<path>{PATH}):(?P<spec>{SPEC})|(?<=`):(?P<cont>{SPEC})|(?<=`)(?P<mention>[^\s`():,]+\.(?:ts|tsx|py|sh|sql|ya?ml|md|json))(?=`)"
)
IDENT_AFTER = re.compile(r"^`?\s*\(`(?P<ident>[^`]+)`")
SIMPLE_IDENT = re.compile(r"^[A-Za-z_][\w.]*(?:\(\))?$")


def _ranges(spec: str) -> list[tuple[int, int]]:
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.append((int(a), int(b or a)))
    return out


def _resolve(path: str, seen: list[str], root: Path) -> str:
    """A bare file name (`store.py`) means the same-named file cited earlier in the row."""
    if "/" in path or (root / path).exists():
        return path
    for earlier in reversed(seen):
        if earlier.rsplit("/", 1)[-1] == path:
            return earlier
    return path


def check(evidence: Path = EVIDENCE, root: Path = ROOT) -> list[str]:
    problems: list[str] = []
    lines_cache: dict[Path, list[str] | None] = {}

    def file_lines(path: Path) -> list[str] | None:
        if path not in lines_cache:
            try:
                lines_cache[path] = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                lines_cache[path] = None
        return lines_cache[path]

    for number, row in enumerate(evidence.read_text(encoding="utf-8").splitlines(), start=1):
        current: str | None = None
        seen: list[str] = []
        for match in CITE.finditer(row):
            if match.group("mention"):
                if seen:  # only a row's first path can be continued by a bare `:N`
                    continue
                current = _resolve(match.group("mention"), seen, root)
                seen.append(current)
                continue
            if match.group("path"):
                current, spec = _resolve(match.group("path"), seen, root), match.group("spec")
                seen.append(current)
            else:
                spec = match.group("cont")
                if current is None:
                    problems.append(f"{evidence.name}:{number}: `:{spec}` has no path before it")
                    continue
            label = f"{current}:{spec}"
            target = root / current
            lines = file_lines(target)
            if lines is None:
                if "node_modules/" in current:
                    print(
                        f"note: {current} not checked (node_modules is not installed here)",
                        file=sys.stderr,
                    )
                    continue
                problems.append(f"{evidence.name}:{number}: {label}: no such file")
                continue
            ranges = _ranges(spec)
            bad = False
            for start, end in ranges:
                if start < 1 or end < start or end > len(lines):
                    size = f"{len(lines)} lines"
                    problems.append(
                        f"{evidence.name}:{number}: {label}: lines {start}-{end} outside the file ({size})"
                    )
                    bad = True
            if bad:
                continue
            ident_match = IDENT_AFTER.match(row[match.end() :])
            if ident_match and SIMPLE_IDENT.match(ident_match.group("ident")):
                ident = ident_match.group("ident")
                if "." in ident and not ident.endswith("()"):
                    ident = ident.rsplit(".", 1)[1]  # table.column: the column
                text = "\n".join("\n".join(lines[s - 1 : e]) for s, e in ranges)
                if ident not in text:
                    problems.append(f"{evidence.name}:{number}: {label}: `{ident}` is not in the cited lines")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evidence", nargs="?", type=Path, default=EVIDENCE)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    problems = check(args.evidence, args.root)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        print(f"{len(problems)} bad cite(s)", file=sys.stderr)
        return 1
    print("privacy evidence cites ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
