"""Generate the before/after examples on the site's format pages.

Each format page (/convert/[format]) shows one real conversion of one of
the demo samples: what a plain text extraction returns (the baseline from
`papyrus.compare`) beside the Markdown the engine writes. This script makes
the samples with scripts/make_samples.py in a temporary folder, converts
each one, and writes the first 30 lines of each side to
web/content/format-examples.json, so the page can never show output the
engine doesn't produce.

    python scripts/make_format_examples.py          # rewrite the JSON
    python scripts/make_format_examples.py --check  # exit 1 if it is stale

The Markdown is converted without its YAML frontmatter: the frontmatter
carries the conversion time and the sample's sha256 (the office formats zip
with the current time), which would change on every run. Blank-line runs
are folded to one blank line so the excerpt shows text, not whitespace.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "web" / "content" / "format-examples.json"
MAX_LINES = 30

# Format page slug -> demo sample (web/lib/format-pages.ts). The website page
# borrows the HTML example and the ChatGPT/Claude page the PDF one.
EXAMPLES = {
    "pdf": "annual-report.pdf",
    "word": "quarterly-review.docx",
    "excel": "revenue-model.xlsx",
    "powerpoint": "launch-deck.pptx",
    "html": "sample.html",
    "csv": "sample.csv",
    "json": "sample.json",
    "epub": "sample.epub",
}


def _make_samples(out: Path) -> None:
    spec = importlib.util.spec_from_file_location("make_samples", ROOT / "scripts" / "make_samples.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUT = out
    module.main()


def excerpt(text: str) -> str:
    """The first MAX_LINES lines, trailing spaces trimmed and blank runs folded."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    folded = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip("\n")
    return "\n".join(folded.split("\n")[:MAX_LINES]).rstrip()


def build() -> dict[str, dict[str, str]]:
    from papyrus import ConvertOptions, convert_bytes
    from papyrus.compare import compare

    options = ConvertOptions(frontmatter=False)
    examples: dict[str, dict[str, str]] = {}
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        _make_samples(out)
        for slug, name in EXAMPLES.items():
            data = (out / name).read_bytes()
            result = convert_bytes(data, name, options)
            comparison = compare(data, result)
            examples[slug] = {"before": excerpt(comparison.baseline), "after": excerpt(result.markdown)}
    return examples


def render(examples: dict[str, dict[str, str]]) -> str:
    return json.dumps(examples, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    text = render(build())
    if "--check" in argv:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print(
                f"{OUTPUT.relative_to(ROOT)} is stale: run scripts/make_format_examples.py",
                file=sys.stderr,
            )
            return 1
        print(f"{OUTPUT.relative_to(ROOT)} is current")
        return 0
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(EXAMPLES)} examples)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
