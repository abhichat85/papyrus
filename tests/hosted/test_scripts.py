"""The founder's scripts: invite, weekly stats, API smoke."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def _run(script: str, url: str, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )


def test_invite_is_idempotent_and_lowercases(conn, database_url):
    for _ in range(2):
        r = _run("invite.py", database_url, "Ada@Example.COM", "--note", "friend")
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip() == "invited ada@example.com"
    rows = conn.execute("select email, note from invites").fetchall()
    assert rows == [("ada@example.com", "friend")]


def test_invite_requires_database_url_and_never_prints_it():
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "invite.py"), "a@b.co"],
        env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 2


def test_dev_stats_prints_five_labelled_lines(conn, database_url):
    uid = conn.execute("insert into users (email) values ('a@b.co') returning id").fetchone()[0]
    old = conn.execute(
        "insert into users (email, created_at) values ('old@b.co', now() - interval '30 days') returning id"
    ).fetchone()[0]
    conn.execute(
        "insert into api_keys (user_id, name, prefix, key_hash, last_used_at) values (%s,'k','p','h1',now())",
        (uid,),
    )
    conn.execute(
        "insert into api_keys (user_id, name, prefix, key_hash, created_at, last_used_at) "
        "values (%s,'k','p','h2', now() - interval '40 days', now() - interval '40 days')",
        (old,),
    )
    conn.execute(
        "insert into usage_periods (user_id, period_start, period_end, pages) "
        "values (%s, date_trunc('month', now())::date, "
        "(date_trunc('month', now()) + interval '1 month')::date, 42)",
        (uid,),
    )
    conn.execute("insert into access_requests (email, note) values ('x@y.z', 'secret note')")
    r = _run("dev_stats.py", database_url)
    assert r.returncode == 0, r.stderr
    lines = r.stdout.strip().splitlines()
    assert len(lines) == 5
    got = {m.group(1): int(m.group(2)) for m in (re.match(r"(.+?):\s+(\d+)$", ln) for ln in lines)}
    assert got == {
        "signups this week": 1,
        "keys created this week": 1,
        "keys used in the last 30 days": 1,
        "pages this month": 42,
        "open access requests": 1,
    }
    assert "x@y.z" not in r.stdout and "secret" not in r.stdout


def test_smoke_script_never_leaks_the_key():
    text = (SCRIPTS / "smoke_api.sh").read_text()
    assert "set -x" not in text
    assert "set -euo pipefail" in text
    assert not re.search(r"echo[^\n]*\$\{?PAPYRUS_TEST_KEY", text)
    assert not re.search(r"printf[^\n]*\$\{?PAPYRUS_TEST_KEY", text)
    assert "PAPYRUS_API_URL" in text


def test_smoke_script_requires_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("PAPYRUS_")}
    r = subprocess.run(["bash", str(SCRIPTS / "smoke_api.sh")], env=env, capture_output=True, text=True)
    assert r.returncode != 0
    assert "PAPYRUS_API_URL" in r.stderr
