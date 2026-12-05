"""With PAPYRUS_HOSTED unset the engine is exactly as before, even with DATABASE_URL set.

Run in a subprocess so this process's imports cannot hide or cause one:
no database driver and no ``papyrus.hosted`` module is imported, a
conversion answers as it does without the variable, and the shared-key
site mode (``PAPYRUS_API_KEY``) still works.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = textwrap.dedent(
    """
    import json, sys
    from fastapi.testclient import TestClient
    from papyrus.api.main import app

    c = TestClient(app)
    files = {"file": ("note.txt", b"Hello hosted-off world.", "text/plain")}
    # No frontmatter: its converted_at would differ between the two runs.
    r = c.post("/v1/convert", files=files, data={"frontmatter": "false"})
    body = r.json()
    body.pop("duration_ms", None)
    out = {
        "status": r.status_code,
        "pages": r.headers.get("x-papyrus-pages"),
        "body": body,
        "hosted": getattr(app.state, "hosted", None),
        "middleware": len(app.user_middleware),
        "loaded": sorted(
            m for m in sys.modules if m == "psycopg" or m.startswith(("psycopg.", "papyrus.hosted"))
        ),
    }
    if len(sys.argv) > 1:
        out["nokey"] = c.post("/v1/detect", files=files).status_code
        out["wrong"] = c.post("/v1/detect", files=files, headers={"x-papyrus-key": "nope"}).status_code
        out["right"] = c.post("/v1/detect", files=files, headers={"x-papyrus-key": "s3cret"}).status_code
    print(json.dumps(out))
    """
)


def _run(env: dict[str, str], *args: str) -> dict:
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("PAPYRUS_")}
    child_env.pop("DATABASE_URL", None)
    child_env.update(env)
    child_env["PYTHONPATH"] = str(ROOT / "src")
    done = subprocess.run(
        [sys.executable, "-c", SCRIPT, *args], env=child_env, capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_hosted_off_with_a_database_url_imports_and_changes_nothing():
    off = _run({"DATABASE_URL": "postgres://invalid"})
    plain = _run({})
    assert off["loaded"] == [], off["loaded"]
    assert off["hosted"] is None
    assert off["status"] == 200
    assert off == plain


@pytest.mark.parametrize("value", ["0", "", "true"])
def test_only_exactly_1_turns_hosted_on(value):
    out = _run({"PAPYRUS_HOSTED": value, "DATABASE_URL": "postgres://invalid"})
    assert out["loaded"] == [] and out["hosted"] is None and out["status"] == 200


def test_shared_key_site_mode_is_unchanged_with_a_database_url():
    out = _run({"DATABASE_URL": "postgres://invalid", "PAPYRUS_API_KEY": "s3cret"}, "keyed")
    assert out["loaded"] == []
    assert (out["nokey"], out["wrong"], out["right"]) == (401, 401, 200)
