"""The founder's scripts: invite, weekly stats, API smoke."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"


def _run(script: str, url: str, *args: str):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )


@pytest.fixture()
def iso(fresh_database, run_migrate):
    """(url, connection) for a migrated database of this test alone: these tests assert exact counts."""
    import psycopg

    result = run_migrate(fresh_database)
    assert result.returncode == 0, result.stderr
    with psycopg.connect(fresh_database, autocommit=True) as c:
        yield fresh_database, c


def test_invite_is_idempotent_and_lowercases(iso):
    database_url, conn = iso
    for _ in range(2):
        r = _run("invite.py", database_url, "Ada@Example.COM", "--note", "friend")
        assert r.returncode == 0, r.stderr
        assert r.stdout.strip() == "invited ada@example.com"
    rows = conn.execute("select email, note from invites").fetchall()
    assert rows == [("ada@example.com", "friend")]


def test_invite_request_invites_the_accounts_verified_email_not_the_reply_to(iso):
    database_url, conn = iso
    uid = conn.execute("insert into users (email) values ('Ada@GitHub.example') returning id").fetchone()[0]
    rid = conn.execute(
        "insert into access_requests (user_id, email) values (%s, 'ada@work.example') returning id", (uid,)
    ).fetchone()[0]
    r = _run("invite.py", database_url, "--request", str(rid), "--note", "from request")
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "invited ada@github.example"
    rows = conn.execute("select email, note from invites").fetchall()
    assert rows == [("ada@github.example", "from request")]


def test_invite_request_refuses_an_account_without_an_email_or_a_missing_request(iso):
    database_url, conn = iso
    uid = conn.execute("insert into users (email) values (null) returning id").fetchone()[0]
    rid = conn.execute(
        "insert into access_requests (user_id, email) values (%s, 'typed@example.com') returning id", (uid,)
    ).fetchone()[0]
    r = _run("invite.py", database_url, "--request", str(rid))
    assert r.returncode == 1
    assert "no verified GitHub email" in r.stderr
    orphan = conn.execute(
        "insert into access_requests (user_id, email) values (null, 'gone@example.com') returning id"
    ).fetchone()[0]
    r = _run("invite.py", database_url, "--request", str(orphan))
    assert r.returncode == 1 and "has no account" in r.stderr
    r = _run("invite.py", database_url, "--request", str(orphan + 100))
    assert r.returncode == 1 and "no access request" in r.stderr
    assert conn.execute("select count(*) from invites").fetchone()[0] == 0


def test_invite_takes_an_email_or_a_request_not_both():
    for args in ([], ["a@b.co", "--request", "1"]):
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "invite.py"), *args],
            env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
            capture_output=True,
            text=True,
        )
        assert r.returncode == 2, args


def test_invite_requires_database_url_and_never_prints_it():
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "invite.py"), "a@b.co"],
        env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
        capture_output=True,
        text=True,
    )
    assert r.returncode == 2
    assert "postgres" not in r.stdout + r.stderr


def test_invite_failure_never_prints_the_url():
    pytest.importorskip("psycopg")
    secret = "postgresql://user:hunter2secret@127.0.0.1:1/nope"
    r = _run("invite.py", secret, "a@b.co")
    assert r.returncode == 1
    assert "hunter2secret" not in r.stdout + r.stderr
    assert "invite failed:" in r.stderr


def test_dev_stats_prints_five_labelled_lines(iso):
    database_url, conn = iso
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


KEY = "pap_live_" + "Z" * 43
WELL_FORMED_UNKNOWN = "pap_live_" + "A" * 43
SHAPE = {"error": "unauthorized", "code": "invalid_key", "detail": "no", "request_id": "r1"}


def _stub(mode: str):
    """A stub API in a thread. Returns (server, base_url)."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, status, body=b"{}", headers=()):
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for k, v in headers:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            self._send(500 if mode == "bad_health" else 200)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n:
                self.rfile.read(n)
            auth = self.headers.get("Authorization", "")
            shape = json.dumps({} if mode == "no_shape" else SHAPE).encode()
            if auth == f"Bearer {KEY}":
                hdrs = [] if mode == "no_pages" else [("X-Papyrus-Pages", "1")]
                self._send(200, b"{}", hdrs)
            elif auth == f"Bearer {WELL_FORMED_UNKNOWN}" and mode == "unknown_ok":
                self._send(200, b"{}", [("X-Papyrus-Pages", "1")])
            else:
                self._send(401, shape)

    server = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def _smoke(mode: str):
    server, url = _stub(mode)
    try:
        env = {
            **os.environ,
            "PAPYRUS_API_URL": url,
            "PAPYRUS_TEST_KEY": KEY,
            "PYTHON": sys.executable,
        }
        return subprocess.run(
            ["bash", str(SCRIPTS / "smoke_api.sh")], env=env, capture_output=True, text=True, timeout=120
        )
    finally:
        server.shutdown()


def test_smoke_passes_against_a_good_api_and_hides_the_key():
    r = _smoke("good")
    assert r.returncode == 0, r.stdout + r.stderr
    assert KEY not in r.stdout + r.stderr
    assert r.stdout.count("ok ") == 5


@pytest.mark.parametrize("mode", ["bad_health", "no_pages", "no_shape", "unknown_ok"])
def test_smoke_fails_when_any_check_fails(mode):
    r = _smoke(mode)
    assert r.returncode != 0, r.stdout
    assert "FAIL" in r.stderr
    assert KEY not in r.stdout + r.stderr
