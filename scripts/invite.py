#!/usr/bin/env python3
"""Invite one person to the Papyrus Dev private beta.

    DATABASE_URL=... scripts/invite.py <email> [--note TEXT]

Stores the lower-cased email in `invites`; running it twice is harmless.
Prints `invited <email>`, never the database URL.
"""

from __future__ import annotations

import argparse
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Invite an email to the Dev beta.")
    parser.add_argument("email")
    parser.add_argument("--note", default=None, help="a private reminder of who this is")
    args = parser.parse_args()

    email = args.email.strip().lower()
    if "@" not in email or email.startswith("@") or email.endswith("@"):
        print("that does not look like an email address", file=sys.stderr)
        return 2
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    import psycopg

    try:
        with psycopg.connect(url, autocommit=True) as conn:
            # Re-inviting keeps the first row; a new note replaces the old one.
            conn.execute(
                "insert into invites (email, note) values (%s, %s) "
                "on conflict (email) do update set note = coalesce(excluded.note, invites.note)",
                (email, args.note),
            )
    except psycopg.Error as exc:
        print(f"invite failed: {type(exc).__name__}: {str(exc).splitlines()[0]}", file=sys.stderr)
        return 1
    print(f"invited {email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
