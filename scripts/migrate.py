#!/usr/bin/env python3
"""Apply deploy/sql/*.sql to the database in DATABASE_URL, in name order.

Each file runs in its own transaction and is recorded in schema_migrations;
versions already recorded are skipped. Prints only the names of the versions
it applies, never the URL.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

SQL_DIR = Path(__file__).resolve().parent.parent / "deploy" / "sql"


def main() -> int:
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    import psycopg

    files = sorted(SQL_DIR.glob("*.sql"))
    try:
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute(
                "create table if not exists schema_migrations ("
                "version text primary key, applied_at timestamptz default now())"
            )
            # One migrator at a time.
            conn.execute("select pg_advisory_lock(7316620)")
            done = {r[0] for r in conn.execute("select version from schema_migrations")}
            for path in files:
                version = path.stem
                if version in done:
                    continue
                with conn.transaction():
                    conn.execute(path.read_text())
                    conn.execute("insert into schema_migrations (version) values (%s)", (version,))
                print(version)
    except psycopg.Error as exc:
        # Never echo the connection string; the class name and message suffice.
        print(f"migration failed: {type(exc).__name__}: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
