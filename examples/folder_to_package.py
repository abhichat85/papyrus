"""Convert every file in a folder into a Papyrus package.

    python examples/folder_to_package.py IN_DIR OUT_DIR

Each file becomes `<stem>.md` and `<stem>.chunks.jsonl`, plus an `assets/`
folder for any extracted images, written by `ConversionResult.write`.
Output names follow the CLI's rule for a folder (`papyrus convert DIR -o OUT`):
files are taken in sorted order, the first `report.*` becomes `report`, and a
later file with the same stem gets its extension (`report-pdf`), then a counter
(`report-2`). The folder is not searched recursively: subfolders are skipped.
One line per file says what happened. A file Papyrus cannot read is
reported and skipped; it does not stop the run.
"""

from __future__ import annotations

import sys
from pathlib import Path

from papyrus import Converter, ConvertOptions, PapyrusError
from papyrus.cli import _collect
from papyrus.naming import output_stem  # the CLI's own naming, so the two agree


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    in_dir, out_dir = Path(argv[0]), Path(argv[1])
    converter = Converter()
    options = ConvertOptions(chunk=True)
    used: set[str] = set()
    failed = converted = 0

    for path in _collect([in_dir], recursive=False):
        try:
            result = converter.convert(path, options)
            # Reserve the stem only after a successful convert, as the CLI does,
            # so a file that fails does not take a name from one that works.
            stem = output_stem(path, [in_dir], used)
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
