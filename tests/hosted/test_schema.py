from __future__ import annotations

import pytest

TABLES = {
    "users": {
        "id",
        "name",
        "email",
        "emailVerified",
        "image",
        "plan",
        "created_at",
        "paddle_customer_id",
        "paddle_subscription_id",
        "subscription_status",
        "current_period_end",
    },
    "accounts": {
        "id",
        "userId",
        "type",
        "provider",
        "providerAccountId",
        "refresh_token",
        "access_token",
        "expires_at",
        "id_token",
        "scope",
        "session_state",
        "token_type",
    },
    "sessions": {"id", "userId", "expires", "sessionToken"},
    "verification_token": {"identifier", "expires", "token"},
    "api_keys": {"id", "user_id", "name", "prefix", "key_hash", "created_at", "last_used_at", "revoked_at"},
    "usage_periods": {"user_id", "period_start", "period_end", "pages", "requests"},
    "usage_events": {
        "id",
        "user_id",
        "key_id",
        "at",
        "endpoint",
        "format",
        "bytes",
        "pages",
        "duration_ms",
        "status",
    },
    "invites": {"email", "invited_at", "note"},
    "access_requests": {"id", "user_id", "email", "monthly_pages", "note", "created_at"},
    "paddle_events": {"id", "processed_at"},
    "schema_migrations": {"version", "applied_at"},
}


def _columns(conn, table):
    rows = conn.execute(
        "select column_name from information_schema.columns "
        "where table_schema = 'public' and table_name = %s",
        (table,),
    ).fetchall()
    return {r[0] for r in rows}


@pytest.mark.parametrize("table", sorted(TABLES))
def test_table_has_its_columns(conn, table):
    assert TABLES[table] <= _columns(conn, table)


def test_authjs_column_types(conn):
    def typ(table, col):
        return conn.execute(
            "select data_type from information_schema.columns where table_name = %s and column_name = %s",
            (table, col),
        ).fetchone()[0]

    assert typ("users", "id") == "integer"
    assert typ("accounts", "userId") == "integer"
    assert typ("accounts", "expires_at") == "bigint"
    assert typ("sessions", "expires") == "timestamp with time zone"
    assert typ("api_keys", "user_id") == "integer"


def test_migrate_twice_is_a_noop(migrate, conn):
    first = migrate()
    assert first.returncode == 0, first.stderr
    assert first.stdout.strip() == ""  # nothing new applied
    versions = [r[0] for r in conn.execute("select version from schema_migrations")]
    assert versions == ["001_dev_beta"]


def test_first_run_prints_only_version_names(fresh_database, run_migrate):
    out = run_migrate(fresh_database)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "001_dev_beta"
    assert "postgresql://" not in out.stdout + out.stderr


def test_deleting_a_user_cascades(conn):
    uid = conn.execute(
        "insert into users (name, email) values ('t', 'cascade@example.com') returning id"
    ).fetchone()[0]
    key_id = conn.execute(
        "insert into api_keys (user_id, name, prefix, key_hash) "
        "values (%s, 'k', 'pap_live_abcde', 'hash-cascade') returning id",
        (uid,),
    ).fetchone()[0]
    conn.execute(
        "insert into usage_periods (user_id, period_start, period_end, pages, requests) "
        "values (%s, '2026-12-01', '2027-01-01', 3, 1)",
        (uid,),
    )
    conn.execute(
        "insert into usage_events (user_id, key_id, endpoint, pages) values (%s, %s, '/v1/convert', 3)",
        (uid, key_id),
    )
    conn.execute(
        'insert into accounts ("userId", type, provider, "providerAccountId") '
        "values (%s, 'oauth', 'github', '1')",
        (uid,),
    )
    conn.execute("insert into access_requests (user_id, email) values (%s, 'cascade@example.com')", (uid,))

    conn.execute("delete from users where id = %s", (uid,))

    for table, col in [
        ("api_keys", "user_id"),
        ("usage_periods", "user_id"),
        ("usage_events", "user_id"),
        ("accounts", '"userId"'),
    ]:
        n = conn.execute(f"select count(*) from {table} where {col} = %s", (uid,)).fetchone()[0]
        assert n == 0, table
    row = conn.execute("select user_id from access_requests where email = 'cascade@example.com'").fetchone()
    assert row == (None,)  # set null, the request survives


def test_key_hash_is_unique(conn):
    import psycopg

    uid = conn.execute("insert into users (email) values ('uniq@example.com') returning id").fetchone()[0]
    sql = "insert into api_keys (user_id, name, prefix, key_hash) values (%s, 'k', 'p', 'same-hash')"
    conn.execute(sql, (uid,))
    with pytest.raises(psycopg.errors.UniqueViolation):
        conn.execute(sql, (uid,))
