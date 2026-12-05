"""HostedStore contract: MemoryStore and PostgresStore pass the same tests.

The Postgres half needs PAPYRUS_TEST_DATABASE_URL (and psycopg) and skips
without it; the memory half always runs.
"""

from __future__ import annotations

import sys
import threading
from datetime import UTC, date, datetime, timedelta

import pytest

from papyrus.hosted import keys
from papyrus.hosted.plans import PLANS
from papyrus.hosted.store import (
    Account,
    CachedStore,
    MemoryStore,
    PostgresStore,
    StoreError,
    UsageEvent,
)

FREE = PLANS["free"]
DEC = (date(2026, 12, 1), date(2027, 1, 1))
JAN = (date(2027, 1, 1), date(2027, 2, 1))


def event(pages=3, **kw):
    fields = {
        "endpoint": "/v1/convert",
        "format": "markdown",
        "bytes": 2048,
        "duration_ms": 120,
        "status": 200,
    }
    fields.update(kw)
    return UsageEvent(pages=pages, **fields)


# --- seeders: the same verbs against each backend ---------------------------


class MemorySeeder:
    def __init__(self, store: MemoryStore):
        self.store = store

    def add_user(self, plan="free"):
        return self.store.add_user(plan)

    def add_key(self, user_id, key):
        return self.store.add_key(user_id, key)

    def revoke(self, key_id):
        self.store.revoke_key(key_id)

    def events(self, user_id):
        return [e for e in self.store.events if e["user_id"] == user_id]

    def period(self, user_id, start):
        row = self.store.periods.get((user_id, start))
        return None if row is None else (row["period_end"], row["pages"], row["requests"])

    def last_used(self, key_id):
        return self.store.last_used.get(key_id)


class PostgresSeeder:
    def __init__(self, conn):
        self.conn = conn

    def add_user(self, plan="free"):
        return self.conn.execute("insert into users (plan) values (%s) returning id", (plan,)).fetchone()[0]

    def add_key(self, user_id, key):
        row = self.conn.execute(
            "insert into api_keys (user_id, name, prefix, key_hash) values (%s, 'test', %s, %s) returning id",
            (user_id, keys.display_prefix(key), keys.hash_key(key)),
        ).fetchone()
        return str(row[0])

    def revoke(self, key_id):
        self.conn.execute("update api_keys set revoked_at = now() where id = %s", (key_id,))

    def events(self, user_id):
        cur = self.conn.execute(
            "select user_id, key_id::text, at, endpoint, format, bytes, pages, duration_ms, status"
            " from usage_events where user_id = %s order by id",
            (user_id,),
        )
        names = [d.name for d in cur.description]
        return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]

    def period(self, user_id, start):
        return self.conn.execute(
            "select period_end, pages, requests from usage_periods where user_id = %s and period_start = %s",
            (user_id, start),
        ).fetchone()

    def last_used(self, key_id):
        return self.conn.execute("select last_used_at from api_keys where id = %s", (key_id,)).fetchone()[0]


@pytest.fixture()
def pg(request):
    conn = request.getfixturevalue("conn")
    database_url = request.getfixturevalue("database_url")
    conn.execute("truncate users, api_keys, usage_periods, usage_events restart identity cascade")
    store = PostgresStore(database_url)
    try:
        yield store, PostgresSeeder(conn), database_url
    finally:
        store.close()


@pytest.fixture(params=["memory", "postgres"])
def backend(request):
    if request.param == "memory":
        store = MemoryStore()
        yield store, MemorySeeder(store)
    else:
        store, seeder, _ = request.getfixturevalue("pg")
        yield store, seeder


# --- contract ---------------------------------------------------------------


def test_lookup_unknown_is_none(backend):
    store, _ = backend
    assert store.lookup(keys.hash_key(keys.new_key())) is None


def test_lookup_known_then_revoked(backend):
    store, seed = backend
    user = seed.add_user()
    key = keys.new_key()
    key_id = seed.add_key(user, key)
    account = store.lookup(keys.hash_key(key))
    assert account == Account(user_id=user, plan=FREE, key_id=key_id, key_prefix=key[:13], revoked=False)
    assert isinstance(account.user_id, int)
    seed.revoke(key_id)
    assert store.lookup(keys.hash_key(key)).revoked is True


def test_unknown_plan_name_falls_back_to_free(backend):
    store, seed = backend
    user = seed.add_user(plan="enterprise")
    key = keys.new_key()
    seed.add_key(user, key)
    assert store.lookup(keys.hash_key(key)).plan == FREE


def test_record_updates_period_events_and_last_used(backend):
    store, seed = backend
    user = seed.add_user()
    key = keys.new_key()
    key_id = seed.add_key(user, key)
    assert store.pages_used(user, DEC[0]) == 0
    assert seed.last_used(key_id) is None

    store.record(user, key_id, DEC, event(pages=3))
    store.record(user, key_id, DEC, event(pages=4, format="json", status=200))

    assert store.pages_used(user, DEC[0]) == 7
    assert seed.period(user, DEC[0]) == (DEC[1], 7, 2)
    assert seed.last_used(key_id) is not None
    rows = seed.events(user)
    assert len(rows) == 2
    first = rows[0]
    assert first["key_id"] == key_id
    assert (first["endpoint"], first["format"], first["bytes"], first["pages"]) == (
        "/v1/convert",
        "markdown",
        2048,
        3,
    )
    assert (first["duration_ms"], first["status"]) == (120, 200)
    assert first["at"].tzinfo is not None
    # Records hold numbers and codes only.
    assert set(first) == {
        "user_id",
        "key_id",
        "at",
        "endpoint",
        "format",
        "bytes",
        "pages",
        "duration_ms",
        "status",
    }


def test_failed_call_counts_a_request_but_no_pages(backend):
    store, seed = backend
    user = seed.add_user()
    key_id = seed.add_key(user, keys.new_key())
    store.record(user, key_id, DEC, event(pages=0, status=413))
    assert store.pages_used(user, DEC[0]) == 0
    assert seed.period(user, DEC[0]) == (DEC[1], 0, 1)
    assert [e["status"] for e in seed.events(user)] == [413]


def test_periods_and_users_are_separate(backend):
    store, seed = backend
    alice, bob = seed.add_user(), seed.add_user()
    alice_key, bob_key = seed.add_key(alice, keys.new_key()), seed.add_key(bob, keys.new_key())
    store.record(alice, alice_key, DEC, event(pages=5))
    store.record(alice, alice_key, JAN, event(pages=2))
    store.record(bob, bob_key, DEC, event(pages=9))
    assert store.pages_used(alice, DEC[0]) == 5
    assert store.pages_used(alice, JAN[0]) == 2
    assert store.pages_used(bob, DEC[0]) == 9
    assert store.pages_used(bob, JAN[0]) == 0


def test_record_rejects_negative_pages(backend):
    store, seed = backend
    user = seed.add_user()
    key_id = seed.add_key(user, keys.new_key())
    with pytest.raises(ValueError):
        store.record(user, key_id, DEC, event(pages=-1))
    assert seed.period(user, DEC[0]) is None


def test_prune_deletes_only_older_events(backend):
    store, seed = backend
    user = seed.add_user()
    key_id = seed.add_key(user, keys.new_key())
    now = datetime.now(UTC)
    store.record(user, key_id, DEC, event(pages=1, at=now - timedelta(days=91)))
    store.record(user, key_id, DEC, event(pages=1, at=now - timedelta(days=95)))
    store.record(user, key_id, DEC, event(pages=1, at=now - timedelta(days=10)))
    store.record(user, key_id, DEC, event(pages=1))
    assert store.prune(now - timedelta(days=90)) == 2
    assert len(seed.events(user)) == 2
    assert store.prune(now - timedelta(days=90)) == 0
    # Pruning events never touches the period totals.
    assert store.pages_used(user, DEC[0]) == 4


def test_three_slots_then_busy(backend):
    store, _ = backend
    leases = [store.try_slot() for _ in range(3)]
    assert all(lease is not None for lease in leases)
    assert sorted(lease.slot for lease in leases) == [1, 2, 3]
    assert store.try_slot() is None
    leases[1].release()
    again = store.try_slot()
    assert again is not None
    assert again.slot == leases[1].slot
    assert store.try_slot() is None
    for lease in (leases[0], leases[2], again):
        lease.release()


def test_double_release_frees_one_slot_only(backend):
    store, _ = backend
    leases = [store.try_slot() for _ in range(3)]
    leases[0].release()
    leases[0].release()
    one = store.try_slot()
    assert one is not None
    assert store.try_slot() is None
    for lease in (one, leases[1], leases[2]):
        lease.release()
    held = [store.try_slot() for _ in range(3)]
    assert all(held)
    for lease in held:
        lease.release()


def test_lease_is_a_context_manager(backend):
    store, _ = backend
    with store.try_slot() as lease:
        assert lease.slot in (1, 2, 3)
    assert [store.try_slot() is not None for _ in range(3)] == [True, True, True]


# --- Postgres only ----------------------------------------------------------


def test_slots_are_shared_across_processes(pg):
    store, _, url = pg
    other = PostgresStore(url)
    try:
        mine = [store.try_slot() for _ in range(2)]
        theirs = other.try_slot()
        assert theirs is not None
        assert other.try_slot() is None
        assert store.try_slot() is None
        theirs.release()
        third = store.try_slot()
        assert third is not None
        for lease in [*mine, third]:
            lease.release()
    finally:
        other.close()


def test_dropped_connection_mid_lease_does_not_leak_a_slot(pg):
    store, seed, _ = pg
    leases = [store.try_slot() for _ in range(3)]
    victim = leases[0]
    seed.conn.execute("select pg_terminate_backend(%s, 5000)", (victim.backend_pid,))
    victim.release()  # must not raise
    victim.release()
    replacement = store.try_slot()
    assert replacement is not None
    assert replacement.slot == victim.slot
    assert store.try_slot() is None
    for lease in (replacement, leases[1], leases[2]):
        lease.release()


def test_record_is_one_transaction(pg):
    store, seed, _ = pg
    user = seed.add_user()
    key_id = seed.add_key(user, keys.new_key())
    # A key id that is not a uuid fails the event insert after the period upsert.
    with pytest.raises(StoreError):
        store.record(user, "not-a-uuid", DEC, event(pages=5))
    assert seed.period(user, DEC[0]) is None
    assert seed.events(user) == []
    store.record(user, key_id, DEC, event(pages=5))
    assert store.pages_used(user, DEC[0]) == 5


def test_concurrent_records_all_count(pg):
    store, seed, _ = pg
    user = seed.add_user()
    key_id = seed.add_key(user, keys.new_key())
    threads = [
        threading.Thread(target=store.record, args=(user, key_id, DEC, event(pages=2))) for _ in range(8)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert seed.period(user, DEC[0]) == (DEC[1], 16, 8)


def test_reads_survive_a_connection_dropped_while_idle(pg):
    store, seed, _ = pg
    user = seed.add_user()
    key = keys.new_key()
    seed.add_key(user, key)
    assert store.lookup(keys.hash_key(key)) is not None
    # Kill every other session on this database, as a suspending server would.
    seed.conn.execute(
        "select pg_terminate_backend(pid, 5000) from pg_stat_activity"
        " where datname = current_database() and pid <> pg_backend_pid()"
    )
    assert store.lookup(keys.hash_key(key)) is not None
    assert store.pages_used(user, DEC[0]) == 0


def _terminate_others(conn):
    conn.execute(
        "select pg_terminate_backend(pid, 5000) from pg_stat_activity"
        " where datname = current_database() and pid <> pg_backend_pid()"
    )


def test_reads_survive_every_idle_connection_dying(pg):
    store, seed, _ = pg
    user = seed.add_user()
    key = keys.new_key()
    seed.add_key(user, key)
    # Four idle connections in the pool, then a server restart kills them all.
    held = [store._pool.get() for _ in range(4)]
    for conn, _ in held:
        store._pool.put(conn)
    assert len(store._pool._idle) == 4
    _terminate_others(seed.conn)
    assert store.lookup(keys.hash_key(key)) is not None
    _terminate_others(seed.conn)
    assert store.pages_used(user, DEC[0]) == 0
    _terminate_others(seed.conn)
    assert store.prune(datetime.now(UTC)) == 0


def test_try_slot_survives_every_idle_connection_dying(pg):
    store, seed, _ = pg
    leases = [store.try_slot() for _ in range(3)]
    for lease in leases:
        lease.release()
    assert len(store._slot_pool._idle) == 3
    _terminate_others(seed.conn)
    lease = store.try_slot()
    assert lease is not None
    lease.release()


def test_connections_use_tcp_keepalives(pg):
    store, _, _ = pg
    conn, _ = store._pool.get()
    try:
        params = conn.info.get_parameters()
    finally:
        store._pool.put(conn)
    assert params.get("keepalives") == "1"
    assert params.get("keepalives_idle") == "60"
    assert params.get("keepalives_interval") == "10"
    assert params.get("keepalives_count") == "3"


SERVER_SIDE = {
    "tcp_keepalives_idle": "60",
    "tcp_keepalives_interval": "10",
    "tcp_keepalives_count": "3",
    "tcp_user_timeout": "90000",
}


def _server_settings(conn):
    rows = conn.execute(
        "select name, setting, source from pg_settings where name = any(%s)", (list(SERVER_SIDE),)
    ).fetchall()
    return {name: (setting, source) for name, setting, source in rows}


def test_connections_set_server_side_keepalives(pg):
    store, _, _ = pg
    for pool in (store._pool, store._slot_pool):
        conn, _ = pool.get()
        try:
            settings = _server_settings(conn)
            shown = conn.execute("show tcp_keepalives_idle").fetchone()[0]
        finally:
            pool.put(conn)
        assert shown == "60"
        for name, value in SERVER_SIDE.items():
            setting, source = settings[name]
            assert source == "session", name
            if name == "tcp_user_timeout" and sys.platform != "linux":
                # Without TCP_USER_TIMEOUT (macOS) the server reports 0 even when set.
                assert setting in (value, "0")
            else:
                assert setting == value, name


def test_an_unknown_server_setting_is_skipped(pg, monkeypatch, caplog):
    from papyrus.hosted import store as store_module

    monkeypatch.setattr(
        store_module,
        "SERVER_KEEPALIVES",
        (("papyrus_no_such_setting", "1"), *store_module.SERVER_KEEPALIVES),
    )
    _, _, url = pg
    other = PostgresStore(url)
    try:
        conn, _ = other._pool.get()
        try:
            assert conn.execute("select 1").fetchone() == (1,)
            assert _server_settings(conn)["tcp_keepalives_idle"] == ("60", "session")
        finally:
            other._pool.put(conn)
    finally:
        other.close()
    assert "papyrus_no_such_setting" in caplog.text
    assert "127.0.0.1" not in caplog.text and "postgres@" not in caplog.text


def test_keepalives_are_in_the_connect_params():
    pytest.importorskip("psycopg")
    store = PostgresStore("postgresql://papyrus@127.0.0.1:1/none")
    try:
        for name, value in {
            "keepalives": 1,
            "keepalives_idle": 60,
            "keepalives_interval": 10,
            "keepalives_count": 3,
        }.items():
            assert store._params[name] == value
    finally:
        store.close()


def test_connection_failure_names_no_host_or_user():
    pytest.importorskip("psycopg")
    store = PostgresStore("postgresql://papyrus_probe_user@127.0.0.1:1/papyrus_probe_db?connect_timeout=2")
    try:
        with pytest.raises(StoreError) as caught:
            store.lookup(keys.hash_key(keys.new_key()))
    finally:
        store.close()
    text = str(caught.value)
    assert "database unavailable" in text
    for secret in ("127.0.0.1", "papyrus_probe_user", "papyrus_probe_db", "port 1"):
        assert secret not in text


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://papyrus:hunter2secret%zz@127.0.0.1/db",  # a malformed percent-encoding
        "host=127.0.0.1 password=hunter2secret 'unterminated",
    ],
)
def test_a_malformed_database_url_names_none_of_it(dsn):
    pytest.importorskip("psycopg")
    with pytest.raises(StoreError) as caught:
        PostgresStore(dsn)
    assert str(caught.value) == "invalid DATABASE_URL"
    assert caught.value.__cause__ is None and caught.value.__suppress_context__
    assert "hunter2" not in repr(caught.value)


def test_closed_pool_opens_no_connections():
    pytest.importorskip("psycopg")
    from papyrus.hosted.store import _Pool

    opened = []
    pool = _Pool(lambda: opened.append(1), 2)
    pool.close()
    with pytest.raises(StoreError):
        pool.get()
    with pytest.raises(StoreError):
        pool.get(blocking=False)
    assert opened == []


def test_closed_store_raises():
    pytest.importorskip("psycopg")
    store = PostgresStore("postgresql://papyrus@127.0.0.1:1/none?connect_timeout=2")
    store.close()
    with pytest.raises(StoreError, match="closed"):
        store.lookup(keys.hash_key(keys.new_key()))
    with pytest.raises(StoreError, match="closed"):
        store.try_slot()


def test_database_down_raises_store_error():
    pytest.importorskip("psycopg")
    store = PostgresStore("postgresql://papyrus@127.0.0.1:1/none?connect_timeout=2")
    try:
        with pytest.raises(StoreError):
            store.lookup(keys.hash_key(keys.new_key()))
    finally:
        store.close()


# --- CachedStore -------------------------------------------------------------


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class CountingStore(MemoryStore):
    def __init__(self):
        super().__init__()
        self.lookups = 0
        self.fail = False

    def lookup(self, key_hash):
        self.lookups += 1
        if self.fail:
            raise StoreError("down")
        return super().lookup(key_hash)


def test_cached_store_serves_a_revoked_key_for_up_to_60_seconds():
    inner, clock = CountingStore(), Clock()
    cached = CachedStore(inner, ttl=60, clock=clock)
    user = inner.add_user()
    key = keys.new_key()
    key_id = inner.add_key(user, key)
    digest = keys.hash_key(key)

    assert cached.lookup(digest).revoked is False
    inner.revoke_key(key_id)
    clock.now += 59.9
    assert cached.lookup(digest).revoked is False  # stale inside the window (documented)
    assert inner.lookups == 1
    clock.now += 0.1
    assert cached.lookup(digest).revoked is True
    assert inner.lookups == 2


def test_cached_store_caches_misses():
    inner, clock = CountingStore(), Clock()
    cached = CachedStore(inner, clock=clock)
    user = inner.add_user()
    key = keys.new_key()
    digest = keys.hash_key(key)
    assert cached.lookup(digest) is None
    inner.add_key(user, key)
    clock.now += 30
    assert cached.lookup(digest) is None
    assert inner.lookups == 1
    clock.now += 30
    assert cached.lookup(digest) is not None
    assert inner.lookups == 2


def test_cached_store_does_not_cache_failures():
    inner, clock = CountingStore(), Clock()
    cached = CachedStore(inner, clock=clock)
    digest = keys.hash_key(keys.new_key())
    inner.fail = True
    with pytest.raises(StoreError):
        cached.lookup(digest)
    inner.fail = False
    assert cached.lookup(digest) is None
    assert inner.lookups == 2


def test_cached_store_is_bounded():
    inner, clock = CountingStore(), Clock()
    cached = CachedStore(inner, clock=clock, max_entries=10)
    for _ in range(50):
        cached.lookup(keys.hash_key(keys.new_key()))
    assert len(cached) <= 10


def test_cached_store_delegates_everything_else():
    inner = MemoryStore()
    cached = CachedStore(inner)
    user = inner.add_user()
    key_id = inner.add_key(user, keys.new_key())
    cached.record(user, key_id, DEC, event(pages=6))
    assert cached.pages_used(user, DEC[0]) == 6
    assert inner.pages_used(user, DEC[0]) == 6
    assert cached.prune(datetime.now(UTC) + timedelta(seconds=1)) == 1
    lease = cached.try_slot()
    assert lease is not None
    lease.release()
    cached.close()
