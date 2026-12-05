#!/usr/bin/env python3
"""Invite one person to the Papyrus Dev private beta.

    DATABASE_URL=... scripts/invite.py <email> [--note TEXT]
    DATABASE_URL=... scripts/invite.py --request <id> [--note TEXT]

Stores the lower-cased email in `invites`; running it twice is harmless.
With `--request`, the email is the requesting account's `users.email` (its
verified GitHub email, the one invites are matched to), not the reply-to
address typed into the access form; a request whose account has no email
is refused. Prints `invited <email>`, never the database URL.
"""

from __future__ import annotations

import argparse
import os
import sys


def _valid(email: str) -> bool:
    return "@" in email and not email.startswith("@") and not email.endswith("@")


def main() -> int:
    parser = argparse.ArgumentParser(description="Invite an email to the Dev beta.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("email", nargs="?", help="the email to invite")
    target.add_argument(
        "--request", type=int, metavar="ID", help="invite the account behind access_requests.id ID"
    )
    parser.add_argument("--note", default=None, help="a private reminder of who this is")
    args = parser.parse_args()

    email = None
    if args.email is not None:
        email = args.email.strip().lower()
        if not _valid(email):
            print("that does not look like an email address", file=sys.stderr)
            return 2
    url = os.environ.get("DATABASE_URL")
    if not url:
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2
    import psycopg

    try:
        with psycopg.connect(url, autocommit=True) as conn:
            if args.request is not None:
                row = conn.execute(
                    "select r.user_id, u.email from access_requests r "
                    "left join users u on u.id = r.user_id where r.id = %s",
                    (args.request,),
                ).fetchone()
                if row is None:
                    print(f"no access request {args.request}", file=sys.stderr)
                    return 1
                user_id, stored = row
                if user_id is None:
                    print(f"access request {args.request} has no account (deleted?)", file=sys.stderr)
                    return 1
                email = (stored or "").strip().lower()
                if not _valid(email):
                    print(
                        f"account {user_id} has no verified GitHub email to invite; "
                        "an invite could never match it",
                        file=sys.stderr,
                    )
                    return 1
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
