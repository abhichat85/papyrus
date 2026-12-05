"""The Papyrus Dev usage store: keys to accounts, pages used, usage events, Free slots.

Three implementations of :class:`HostedStore`:

- :class:`PostgresStore` — the real one (psycopg 3, a small built-in pool).
  ``psycopg`` is imported when a ``PostgresStore`` is created, never when
  this module is imported, so the engine without ``PAPYRUS_HOSTED`` loads no
  database driver.
- :class:`MemoryStore` — in-process, for tests.
- :class:`CachedStore` — wraps another store and caches ``lookup`` (hits
  and misses) for 60 s per process. This is why a revoked key keeps working
  for up to 60 s.

Usage rows hold numbers and codes only: key id, time, endpoint, format,
bytes, pages, duration and status. Never file names, content or text.

``DATABASE_URL`` must point at a direct (unpooled) Postgres endpoint: the
Free slots are session-level advisory locks, which a transaction-mode
connection pooler would hand to other clients.
"""

from __future__ import annotations

import contextlib
import itertools
import logging
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Protocol, TypeVar

from .plans import PLANS, Plan

#: First argument of the two-key ``pg_try_advisory_lock(int4, int4)`` that
#: guards the Free conversion slots: ASCII "PAPY". The two-key space is
#: separate from the one-key bigint space (scripts/migrate.py uses that one).
SLOT_LOCK_NAMESPACE = 0x50415059
#: The Free conversion slots, service-wide.
SLOTS = (1, 2, 3)
#: Client side: libpq TCP keepalives, so *this process* notices a dead or
#: unreachable server (and stops waiting on it) within about 60 + 3 × 10 s.
#: They do nothing for the server's view of us.
CLIENT_KEEPALIVES = {"keepalives": 1, "keepalives_idle": 60, "keepalives_interval": 10, "keepalives_count": 3}
#: Server side: per-session settings applied with ``set_config`` right after
#: each connection opens, so *the server* notices a dead client and ends its
#: session — releasing any slot lock it holds — within about 60 + 3 × 10 s
#: of silence (keepalives), or 90 s of unacknowledged data
#: (``tcp_user_timeout``; Linux servers only, others report 0). Without them
#: the server's defaults apply (often 2 hours). A setting the server rejects
#: is skipped; the connection is kept.
SERVER_KEEPALIVES = (
    ("tcp_keepalives_idle", "60"),
    ("tcp_keepalives_interval", "10"),
    ("tcp_keepalives_count", "3"),
    ("tcp_user_timeout", "90000"),
)

log = logging.getLogger(__name__)

T = TypeVar("T")


class StoreError(Exception):
    """The store could not answer (database down, query failed). Fail closed."""


class CommitUnknown(StoreError):
    """``record`` failed at its commit, so the write may have landed: never retry it.

    Any other :class:`StoreError` from ``record`` means nothing was written
    (no connection, or a statement failed and the transaction rolled back).
    """


@dataclass(frozen=True)
class Account:
    """The account behind a key. ``revoked`` keys are returned, not hidden."""

    user_id: int
    plan: Plan
    key_id: str
    key_prefix: str
    revoked: bool


@dataclass(frozen=True)
class UsageEvent:
    """One request's usage. ``at`` defaults to the time of recording."""

    endpoint: str
    format: str | None
    bytes: int
    pages: int
    duration_ms: int
    status: int
    at: datetime | None = None


def plan_named(name: str) -> Plan:
    """The plan for a ``users.plan`` value; an unknown name gets Free, the strictest."""
    return PLANS.get(name, PLANS["free"])


def _check(event: UsageEvent) -> None:
    if event.pages < 0:
        raise ValueError(f"pages must be at least 0, not {event.pages}")


class SlotLease:
    """One held Free conversion slot. ``release()`` is idempotent; use ``with``
    or release in ``finally``."""

    def __init__(self, slot: int):
        self.slot = slot
        self._lock = threading.Lock()
        self._released = False

    def release(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
        self._release()

    def _release(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError

    def __enter__(self) -> SlotLease:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


class HostedStore(Protocol):
    def lookup(self, key_hash: str) -> Account | None: ...

    def pages_used(self, user_id: int, period_start: date) -> int: ...

    def record(self, user_id: int, key_id: str | None, period: tuple[date, date], event: UsageEvent) -> None:
        """One transaction: ``usage_periods`` pages += event.pages and requests += 1,
        one ``usage_events`` row, and the key's ``last_used_at`` = now.

        Raises :class:`StoreError` when nothing was written, or
        :class:`CommitUnknown` when the commit failed and it may have been."""
        ...

    def prune(self, before: datetime) -> int:
        """Delete usage events older than ``before``; returns how many."""
        ...

    def try_slot(self) -> SlotLease | None:
        """A Free conversion slot, or ``None`` when all are taken."""
        ...

    def close(self) -> None: ...


# --- memory -----------------------------------------------------------------


class _MemoryLease(SlotLease):
    def __init__(self, store: MemoryStore, slot: int):
        super().__init__(slot)
        self._store = store

    def _release(self) -> None:
        with self._store._lock:
            self._store._held.discard(self.slot)


class MemoryStore:
    """An in-process :class:`HostedStore` for tests, with seeding helpers."""

    def __init__(self, slots: int = len(SLOTS)):
        self._lock = threading.Lock()
        self._slots = tuple(range(1, slots + 1))
        self._held: set[int] = set()
        self._user_ids = itertools.count(1)
        self.users: dict[int, str] = {}
        self.keys: dict[str, dict[str, Any]] = {}  # key_hash -> row
        self.periods: dict[tuple[int, date], dict[str, Any]] = {}
        self.events: list[dict[str, Any]] = []
        self.last_used: dict[str, datetime] = {}

    # seeding
    def add_user(self, plan: str = "free") -> int:
        with self._lock:
            user_id = next(self._user_ids)
            self.users[user_id] = plan
        return user_id

    def add_key(self, user_id: int, key: str, name: str = "default") -> str:
        from .keys import display_prefix, hash_key

        key_id = str(uuid.uuid4())
        with self._lock:
            self.keys[hash_key(key)] = {
                "id": key_id,
                "user_id": user_id,
                "name": name,
                "prefix": display_prefix(key),
                "revoked": False,
            }
        return key_id

    def revoke_key(self, key_id: str) -> None:
        with self._lock:
            for row in self.keys.values():
                if row["id"] == key_id:
                    row["revoked"] = True

    # HostedStore
    def lookup(self, key_hash: str) -> Account | None:
        with self._lock:
            row = self.keys.get(key_hash)
            if row is None:
                return None
            plan = plan_named(self.users.get(row["user_id"], "free"))
            return Account(row["user_id"], plan, row["id"], row["prefix"], row["revoked"])

    def pages_used(self, user_id: int, period_start: date) -> int:
        with self._lock:
            row = self.periods.get((user_id, period_start))
            return 0 if row is None else row["pages"]

    def record(self, user_id: int, key_id: str | None, period: tuple[date, date], event: UsageEvent) -> None:
        _check(event)
        now = datetime.now(UTC)
        with self._lock:
            row = self.periods.setdefault(
                (user_id, period[0]), {"period_end": period[1], "pages": 0, "requests": 0}
            )
            row["pages"] += event.pages
            row["requests"] += 1
            self.events.append(
                {
                    "user_id": user_id,
                    "key_id": key_id,
                    "at": event.at or now,
                    "endpoint": event.endpoint,
                    "format": event.format,
                    "bytes": event.bytes,
                    "pages": event.pages,
                    "duration_ms": event.duration_ms,
                    "status": event.status,
                }
            )
            if key_id is not None:
                self.last_used[key_id] = now

    def prune(self, before: datetime) -> int:
        with self._lock:
            kept = [e for e in self.events if e["at"] >= before]
            removed = len(self.events) - len(kept)
            self.events[:] = kept
        return removed

    def try_slot(self) -> SlotLease | None:
        with self._lock:
            for slot in self._slots:
                if slot not in self._held:
                    self._held.add(slot)
                    return _MemoryLease(self, slot)
        return None

    def close(self) -> None:
        pass


# --- postgres ---------------------------------------------------------------


class _Pool:
    """A small connection pool: at most ``size`` connections out at once.

    Idle connections unused for ``max_idle`` seconds are closed rather than
    reused (Neon closes them when the compute suspends). Broken connections,
    or ones left inside a transaction, are closed when returned. A closed
    pool opens no more connections.
    """

    def __init__(
        self, connect: Callable[[], Any], size: int, *, timeout: float = 10.0, max_idle: float = 60.0
    ):
        from psycopg import pq

        self._idle_status = pq.TransactionStatus.IDLE
        self._connect = connect
        self._sem = threading.BoundedSemaphore(size)
        self._timeout = timeout
        self._max_idle = max_idle
        self._idle: list[tuple[float, Any]] = []
        self._lock = threading.Lock()
        self._closed = False

    def get(self, *, blocking: bool = True, fresh: bool = False) -> tuple[Any, bool] | None:
        """``(connection, fresh)``, or ``None`` when non-blocking and all are out.

        ``fresh=True`` closes every idle connection and opens a new one: after
        one idle connection turned out dead (server restart, failover), the
        rest are suspect too.
        """
        if self._closed:
            raise StoreError("store is closed")
        if fresh:
            self._drop_idle()
        acquired = self._sem.acquire(timeout=self._timeout) if blocking else self._sem.acquire(blocking=False)
        if not acquired:
            if blocking:
                raise StoreError("no database connection free")
            return None
        try:
            if self._closed:
                raise StoreError("store is closed")
            now = time.monotonic()
            while True:
                with self._lock:
                    item = self._idle.pop() if self._idle else None
                if item is None:
                    return self._connect(), True
                since, conn = item
                if now - since <= self._max_idle and not (conn.closed or conn.broken):
                    return conn, False
                _close(conn)
        except BaseException:
            self._sem.release()
            raise

    def put(self, conn: Any, *, discard: bool = False) -> None:
        try:
            healthy = (
                not discard
                and not self._closed
                and not conn.closed
                and not conn.broken
                and conn.info.transaction_status == self._idle_status
            )
            if healthy:
                with self._lock:
                    self._idle.append((time.monotonic(), conn))
            else:
                _close(conn)
        finally:
            self._sem.release()

    def _drop_idle(self) -> None:
        with self._lock:
            idle, self._idle = self._idle, []
        for _, conn in idle:
            _close(conn)

    def close(self) -> None:
        self._closed = True
        self._drop_idle()


def _close(conn: Any) -> None:
    with contextlib.suppress(Exception):
        conn.close()


#: The text of every connection-level failure. psycopg's own message names
#: the host and user, so it is never passed on.
UNAVAILABLE = "database unavailable"


def _store_error(exc: BaseException) -> StoreError:
    """A StoreError that never carries the host, user or connection string."""
    import psycopg

    if isinstance(exc, psycopg.OperationalError):
        return StoreError(f"{type(exc).__name__}: {UNAVAILABLE}")
    first = str(exc).splitlines()[0] if str(exc) else ""
    return StoreError(f"{type(exc).__name__}: {first}")


class _PgLease(SlotLease):
    def __init__(self, pool: _Pool, conn: Any, slot: int):
        super().__init__(slot)
        self._pool = pool
        self._conn = conn
        self.backend_pid: int = conn.info.backend_pid

    def _release(self) -> None:
        try:
            row = self._conn.execute(
                "select pg_advisory_unlock(%s, %s)", (SLOT_LOCK_NAMESPACE, self.slot)
            ).fetchone()
            unlocked = bool(row and row[0])
        except Exception:
            # The connection is gone, and its session-level lock with it.
            unlocked = False
        # A connection that might still hold the lock is never reused.
        self._pool.put(self._conn, discard=not unlocked)
        self._conn = None


_LOOKUP = """
select k.id::text, k.user_id, k.prefix, k.revoked_at is not null, u.plan
from api_keys k join users u on u.id = k.user_id
where k.key_hash = %s
"""
_UPSERT_PERIOD = """
insert into usage_periods (user_id, period_start, period_end, pages, requests)
values (%s, %s, %s, %s, 1)
on conflict (user_id, period_start)
do update set pages = usage_periods.pages + excluded.pages, requests = usage_periods.requests + 1
"""
_INSERT_EVENT = """
insert into usage_events (user_id, key_id, at, endpoint, format, bytes, pages, duration_ms, status)
values (%s, %s, coalesce(%s::timestamptz, now()), %s, %s, %s, %s, %s, %s)
"""


class PostgresStore:
    """:class:`HostedStore` on Postgres (psycopg 3). Connects lazily.

    Slot leases use a separate pool of up to three connections, one per held
    slot, so a process never holds more than all three slots.
    """

    def __init__(self, dsn: str, *, pool_size: int = 4, connect_timeout: int = 5):
        import psycopg
        from psycopg.conninfo import conninfo_to_dict

        self._psycopg = psycopg
        try:
            params = conninfo_to_dict(dsn)
        except Exception:
            # psycopg's message quotes the bad token, which can be part of
            # the password: say nothing more, and drop the cause.
            raise StoreError("invalid DATABASE_URL") from None
        params.setdefault("connect_timeout", connect_timeout)
        for name, value in CLIENT_KEEPALIVES.items():
            params.setdefault(name, value)
        self._params = params
        self._pool = _Pool(self._connect, pool_size)
        self._slot_pool = _Pool(self._connect, len(SLOTS))

    def _connect(self) -> Any:
        psycopg = self._psycopg
        try:
            conn = psycopg.connect(autocommit=True, **self._params)
        except psycopg.Error as exc:
            raise _store_error(exc) from None
        for name, value in SERVER_KEEPALIVES:
            try:
                conn.execute("select set_config(%s, %s, false)", (name, value))
            except psycopg.OperationalError as exc:
                _close(conn)
                raise _store_error(exc) from None
            except psycopg.Error as exc:
                # Unknown or not settable on this server. Autocommit, so nothing
                # is left aborted; log the setting's name and error class only.
                log.warning("papyrus.hosted: server setting %s skipped (%s)", name, type(exc).__name__)
        return conn

    def _run(self, fn: Callable[[Any], T], *, retry: bool) -> T:
        """Run ``fn`` on a pooled connection. With ``retry``, a connection that
        died while idle is replaced once, by a new one (all idle ones dropped)."""
        for attempt in range(2):
            got = self._pool.get(fresh=attempt > 0)
            assert got is not None
            conn, fresh = got
            try:
                result = fn(conn)
            except self._psycopg.OperationalError as exc:
                self._pool.put(conn, discard=True)
                if retry and not fresh and attempt == 0:
                    continue
                raise _store_error(exc) from exc
            except self._psycopg.Error as exc:
                self._pool.put(conn)
                raise _store_error(exc) from exc
            except BaseException:
                self._pool.put(conn)
                raise
            self._pool.put(conn)
            return result
        raise AssertionError("unreachable")  # pragma: no cover

    def lookup(self, key_hash: str) -> Account | None:
        row = self._run(lambda c: c.execute(_LOOKUP, (key_hash,)).fetchone(), retry=True)
        if row is None:
            return None
        key_id, user_id, prefix, revoked, plan = row
        return Account(user_id, plan_named(plan), key_id, prefix, bool(revoked))

    def pages_used(self, user_id: int, period_start: date) -> int:
        row = self._run(
            lambda c: c.execute(
                "select pages from usage_periods where user_id = %s and period_start = %s",
                (user_id, period_start),
            ).fetchone(),
            retry=True,
        )
        return 0 if row is None else int(row[0])

    def record(self, user_id: int, key_id: str | None, period: tuple[date, date], event: UsageEvent) -> None:
        _check(event)
        committing = False

        def write(conn: Any) -> None:
            nonlocal committing
            with conn.transaction():
                conn.execute(_UPSERT_PERIOD, (user_id, period[0], period[1], event.pages))
                conn.execute(
                    _INSERT_EVENT,
                    (
                        user_id,
                        key_id,
                        event.at,
                        event.endpoint,
                        event.format,
                        event.bytes,
                        event.pages,
                        event.duration_ms,
                        event.status,
                    ),
                )
                if key_id is not None:
                    conn.execute("update api_keys set last_used_at = now() where id = %s", (key_id,))
                # Every statement ran; leaving the block commits. A failure
                # from here on is the COMMIT itself, whose outcome the client
                # cannot know (the connection may have died after the server
                # committed). A failure before it rolled the transaction back.
                committing = True

        # Not retried here: the caller owns the single retry, and only for a
        # failure that wrote nothing (errs toward not charging twice).
        try:
            self._run(write, retry=False)
        except StoreError as exc:
            if committing:
                raise CommitUnknown(str(exc)) from exc
            raise

    def prune(self, before: datetime) -> int:
        return self._run(
            lambda c: c.execute("delete from usage_events where at < %s", (before,)).rowcount,
            retry=True,
        )

    def try_slot(self) -> SlotLease | None:
        for attempt in range(2):
            got = self._slot_pool.get(blocking=False, fresh=attempt > 0)
            if got is None:
                return None  # this process already holds every slot
            conn, fresh = got
            try:
                for slot in SLOTS:
                    row = conn.execute(
                        "select pg_try_advisory_lock(%s, %s)", (SLOT_LOCK_NAMESPACE, slot)
                    ).fetchone()
                    if row and row[0]:
                        return _PgLease(self._slot_pool, conn, slot)
            except self._psycopg.OperationalError as exc:
                self._slot_pool.put(conn, discard=True)
                if not fresh and attempt == 0:
                    continue
                raise _store_error(exc) from exc
            except BaseException as exc:
                # Unknown state: never reuse a connection that may hold a lock.
                self._slot_pool.put(conn, discard=True)
                if isinstance(exc, self._psycopg.Error):
                    raise _store_error(exc) from exc
                raise
            self._slot_pool.put(conn)
            return None
        raise AssertionError("unreachable")  # pragma: no cover

    def close(self) -> None:
        self._pool.close()
        self._slot_pool.close()


# --- cache ------------------------------------------------------------------


class CachedStore:
    """Caches ``lookup`` results (hits and misses) for ``ttl`` seconds.

    Revocation therefore takes effect within ``ttl`` (60 s). Failures are
    not cached. At most ``max_entries`` are kept; the oldest go first.
    Everything else passes straight through.
    """

    def __init__(
        self,
        inner: HostedStore,
        ttl: float = 60.0,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_entries: int = 10_000,
    ):
        self.inner = inner
        self._ttl = ttl
        self._clock = clock
        self._max = max_entries
        self._lock = threading.Lock()
        self._cache: OrderedDict[str, tuple[float, Account | None]] = OrderedDict()

    def __len__(self) -> int:
        return len(self._cache)

    def lookup(self, key_hash: str) -> Account | None:
        now = self._clock()
        with self._lock:
            hit = self._cache.get(key_hash)
            if hit is not None and now - hit[0] < self._ttl:
                return hit[1]
        account = self.inner.lookup(key_hash)
        with self._lock:
            self._cache[key_hash] = (now, account)
            self._cache.move_to_end(key_hash)
            while len(self._cache) > self._max:
                self._cache.popitem(last=False)
        return account

    def pages_used(self, user_id: int, period_start: date) -> int:
        return self.inner.pages_used(user_id, period_start)

    def record(self, user_id: int, key_id: str | None, period: tuple[date, date], event: UsageEvent) -> None:
        self.inner.record(user_id, key_id, period, event)

    def prune(self, before: datetime) -> int:
        return self.inner.prune(before)

    def try_slot(self) -> SlotLease | None:
        return self.inner.try_slot()

    def close(self) -> None:
        self.inner.close()
