"""Copy the repo's own Markdown (and the format matrix) into web/content/,
and write the Papyrus Dev plans there as JSON.

Vercel deploys web/ alone, so the site can't read bench/, src/ or the repo
root at build time. tests/test_web_content_sync.py fails when a copy drifts
from its source; run this to bring them back in line.
"""

from __future__ import annotations

import json
import shutil
import sys
from dataclasses import asdict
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

#: The plans behind /pricing and /dev, from src/papyrus/hosted/plans.py.
PLANS_COPY = "web/content/plans.json"


def render_plans() -> str:
    """``PLANS`` as JSON, one object per plan, fields in declaration order."""
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from papyrus.hosted.plans import PLANS
    finally:
        sys.path.pop(0)
    return json.dumps({name: asdict(plan) for name, plan in PLANS.items()}, indent=2) + "\n"


def main() -> None:
    for src, copy in SYNCED:
        target = ROOT / copy
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / src, target)
        print(f"{src} -> {copy}")
    (ROOT / PLANS_COPY).write_text(render_plans())
    print(f"src/papyrus/hosted/plans.py -> {PLANS_COPY}")


if __name__ == "__main__":
    main()
