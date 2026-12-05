"""Copy the repo's own Markdown (and the format matrix) into web/content/.

Vercel deploys web/ alone, so the site can't read bench/ or the repo root at
build time. tests/test_web_content_sync.py fails when a copy drifts from its
source; run this to bring them back in line.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SYNCED = [
    ("bench/RESULTS.md", "web/content/RESULTS.md"),
    ("bench/PROFILE.md", "web/content/PROFILE.md"),
    ("CHANGELOG.md", "web/content/CHANGELOG.md"),
    ("SECURITY.md", "web/content/SECURITY.md"),
    # The support matrix behind /formats and the /convert/[format] pages.
    ("src/papyrus/formats.json", "web/content/formats.json"),
]


def main() -> None:
    for src, copy in SYNCED:
        target = ROOT / copy
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / src, target)
        print(f"{src} -> {copy}")


if __name__ == "__main__":
    main()
