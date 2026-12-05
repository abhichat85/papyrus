"""Fixtures for the hosted (Postgres) tests; skipped unless PAPYRUS_TEST_DATABASE_URL is set."""

from __future__ import annotations

import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
URL = os.environ.get("PAPYRUS_TEST_DATABASE_URL")


def _with_db(url: str, name: str) -> str:
    base, _, _ = url.rpartition("/")
    return f"{base}/{name}"


@pytest.fixture(scope="session")
def database_url():
    """A fresh, empty database per session, dropped afterwards."""
    if not URL:
        pytest.skip("PAPYRUS_TEST_DATABASE_URL is not set")
    psycopg = pytest.importorskip("psycopg")
    name = f"papyrus_test_{secrets.token_hex(4)}"
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    try:
        yield _with_db(URL, name)
    finally:
        with psycopg.connect(URL, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def _run_migrate(url: str):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "migrate.py")],
        env={**os.environ, "DATABASE_URL": url},
        capture_output=True,
        text=True,
    )


@pytest.fixture(scope="session")
def run_migrate():
    return _run_migrate


@pytest.fixture(scope="session")
def migrate(database_url):
    """Run scripts/migrate.py against the session database."""
    return lambda: _run_migrate(database_url)


@pytest.fixture()
def fresh_database():
    """A separate empty database for one test, dropped afterwards."""
    if not URL:
        pytest.skip("PAPYRUS_TEST_DATABASE_URL is not set")
    psycopg = pytest.importorskip("psycopg")
    name = f"papyrus_test_{secrets.token_hex(4)}"
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    try:
        yield _with_db(URL, name)
    finally:
        with psycopg.connect(URL, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture()
def conn(database_url, migrate):
    import psycopg

    result = migrate()
    assert result.returncode == 0, result.stderr
    with psycopg.connect(database_url, autocommit=True) as c:
        yield c
