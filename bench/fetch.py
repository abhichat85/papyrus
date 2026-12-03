"""Download the public corpus listed in corpus.json.

    python bench/fetch.py <dest-dir>

Files land in <dest-dir> and are never committed: like the test fixtures,
the corpus is rebuilt, not stored. Already-downloaded files are skipped.
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

MANIFEST = Path(__file__).with_name("corpus.json")
MAX_BYTES = 25 * 1024 * 1024
USER_AGENT = "papyrus-bench/0.1 (document conversion test corpus)"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"larger than {MAX_BYTES // 1024 // 1024} MB")
    return data


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    dest = Path(sys.argv[1])
    dest.mkdir(parents=True, exist_ok=True)
    documents = json.loads(MANIFEST.read_text())["documents"]
    failed = 0
    for doc in documents:
        target = dest / doc["name"]
        if target.exists() and target.stat().st_size:
            continue
        try:
            data = fetch(doc["url"])
        except Exception as exc:
            failed += 1
            print(f"FAIL  {doc['name']}: {exc}")
            continue
        target.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()[:12]
        print(f"ok    {doc['name']:<70} {len(data) / 1024:>8.0f} KB  {digest}")
        time.sleep(0.5)  # be polite to the hosts
    print(f"{len(documents) - failed}/{len(documents)} documents in {dest}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
