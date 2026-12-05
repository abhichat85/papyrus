#!/usr/bin/env python3
"""Weekly numbers for the Papyrus Dev private beta, from DATABASE_URL.

Counts only: no emails, notes or keys are printed. The billing period is
read in UTC, as `period_for` does.
"""

from __future__ import annotations

import os
import sys

QUERIES = [
    ("signups this week", "select count(*) from users where created_at >= now() - interval '7 days'"),
    ("keys created this week", "select count(*) from api_keys where created_at >= now() - interval '7 days'"),
    (
        "keys used in the last 30 days",
        "select count(*) from api_keys where last_used_at >= now() - interval '30 days'",
    ),
    (
        "pages this month",
        "select coalesce(sum(pages), 0) from usage_periods "
        "where period_start <= (now() at time zone 'utc')::date "
        "and (now() at time zone 'utc')::date < period_end",
    ),
    ("open access requests", "select count(*) from access_requests"),
]


def main() -> int:
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    import psycopg

    try:
        with psycopg.connect(url, autocommit=True) as conn:
            for label, sql in QUERIES:
                print(f"{label}: {conn.execute(sql).fetchone()[0]}")
    except psycopg.Error as exc:
        print(f"stats failed: {type(exc).__name__}: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
