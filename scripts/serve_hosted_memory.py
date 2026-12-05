"""Test only: serve the API behind the Papyrus Dev gate, with an in-memory store.

scripts/doc_commands.sh runs the Papyrus Dev docs' commands against this, so
they are checked without a database. It has one Free account holding one
key, read from ``PAPYRUS_DEV_KEY``; nothing is written anywhere and
everything goes when the process does. Never deploy it: production is
``PAPYRUS_HOSTED=1`` with Postgres (deploy/cloudrun-api.sh).

    PAPYRUS_DEV_KEY=pap_live_... python scripts/serve_hosted_memory.py --port 8788
"""

from __future__ import annotations

import argparse
import os
import sys


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8788)
    args = parser.parse_args(argv)

    key = os.environ.get("PAPYRUS_DEV_KEY", "")
    from papyrus.hosted.keys import is_well_formed

    if not is_well_formed(key):
        print("set PAPYRUS_DEV_KEY to a pap_live_ key", file=sys.stderr)
        return 2
    # Importing the API with PAPYRUS_HOSTED=1 would install the Postgres gate.
    os.environ.pop("PAPYRUS_HOSTED", None)

    import uvicorn

    from papyrus.api.main import app
    from papyrus.hosted import MemoryStore, install

    store = MemoryStore()
    store.add_key(store.add_user("free"), key, name="docs")
    install(app, store=store, prune_every=None)
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
