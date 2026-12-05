"""Convert every file in a folder into a Papyrus package.

    python examples/folder_to_package.py IN_DIR OUT_DIR

Each file becomes `<stem>.md`, `<stem>.ir.json`, `<stem>.chunks.jsonl`,
a manifest and any extracted assets, written by `ConversionResult.write`.
One line per file says what happened. A file Papyrus cannot read is
reported and skipped; it does not stop the run.
"""

from __future__ import annotations

import sys
from pathlib import Path

from papyrus import Converter, ConvertOptions, PapyrusError


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    in_dir, out_dir = Path(argv[0]), Path(argv[1])
    converter = Converter()
    options = ConvertOptions(chunk=True)
    used: set[str] = set()
    failed = converted = 0

    for path in sorted(p for p in in_dir.iterdir() if p.is_file()):
        # sample.csv and sample.pdf share a stem; the later one keeps its extension.
        stem = path.stem if path.stem not in used else path.name
        used.add(stem)
        try:
            result = converter.convert(path, options)
            result.write(out_dir, stem=stem)
        except PapyrusError as exc:
            failed += 1
            print(f"{path.name}: skipped ({exc})")
            continue
        converted += 1
        print(
            f"{path.name}: {result.format}, {result.document.word_count} words, "
            f"{len(result.chunks)} chunks, {len(result.warnings)} warnings -> {stem}.md"
        )
    return 1 if failed and not converted else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
