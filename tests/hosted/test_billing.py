"""Billing arithmetic, the in-process ledger of unrecorded pages, and the one retry."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, date, datetime

import pytest

from papyrus.hosted.billing import PENDING_TTL, Ledger, billed, record_usage
from papyrus.hosted.plans import PLANS, period_for
from papyrus.hosted.store import CommitUnknown, MemoryStore, StoreError, UsageEvent

FREE = PLANS["free"]
PERIOD = period_for(FREE, datetime.now(UTC))


def event(pages: int = 3) -> UsageEvent:
    return UsageEvent("/v1/convert", "pdf", 100, pages, 12, 200)


# ── billed ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("pages", "used", "expected"),
    [
        (5, 0, 5),
        (80, 0, 50),  # the plan's pages per document
        (5, 998, 2),  # what is left this period
        (5, 1000, 0),
        (5, 1200, 0),  # over (requests in flight): never negative
        (0, 0, 0),
    ],
)
def test_billed(pages, used, expected):
    assert billed(pages, FREE, used) == expected


def test_billed_reads_the_plan():
    small = replace(FREE, pages_per_month=10, max_pages_per_document=4)
    assert billed(9, small, 0) == 4
    assert billed(9, small, 8) == 2


# ── the ledger ───────────────────────────────────────────────────────

KEY = (1, PERIOD[0])


def test_one_request_is_billed_against_its_count():
    ledger = Ledger()
    token = ledger.open(KEY)
    pages, entry = ledger.bill(token, 5, FREE, used=998)
    assert pages == 2 and entry is not None


def test_concurrent_requests_share_what_was_left():
    ledger = Ledger()
    a, b = ledger.open(KEY), ledger.open(KEY)  # both counted used=998
    assert ledger.bill(a, 5, FREE, used=998)[0] == 2
    assert ledger.bill(b, 5, FREE, used=998)[0] == 0


def test_a_record_finished_after_the_count_is_still_seen():
    # B counted before A's record landed, so B's count misses A's pages.
    ledger = Ledger()
    a, b = ledger.open(KEY), ledger.open(KEY)
    _, entry = ledger.bill(a, 5, FREE, used=998)
    ledger.settle(entry, recorded=True)
    assert ledger.bill(b, 5, FREE, used=998)[0] == 0


def test_a_record_finished_before_the_count_is_not_counted_twice():
    ledger = Ledger()
    a = ledger.open(KEY)
    _, entry = ledger.bill(a, 2, FREE, used=990)
    ledger.settle(entry, recorded=True)
    c = ledger.open(KEY)  # its count (992) already includes A's 2 pages
    assert ledger.bill(c, 5, FREE, used=992)[0] == 5
    assert entry.entry not in ledger._entries.get(KEY, [])  # A's entry is no longer needed


def test_a_failed_record_frees_its_pages():
    ledger = Ledger()
    a, b = ledger.open(KEY), ledger.open(KEY)
    _, entry = ledger.bill(a, 5, FREE, used=998)
    ledger.settle(entry, recorded=False)  # never charged
    assert ledger.bill(b, 5, FREE, used=998)[0] == 2


def test_accounts_and_periods_are_separate():
    ledger = Ledger()
    a = ledger.open(KEY)
    other_account = ledger.open((2, PERIOD[0]))
    next_period = ledger.open((1, date(2099, 1, 1)))
    ledger.bill(a, 5, FREE, used=998)
    assert ledger.bill(other_account, 5, FREE, used=998)[0] == 2
    assert ledger.bill(next_period, 5, FREE, used=998)[0] == 2


def test_closing_is_idempotent_and_the_ledger_empties():
    ledger = Ledger()
    a = ledger.open(KEY)
    ledger.close(a)
    ledger.close(a)
    b = ledger.open(KEY)
    _, entry = ledger.bill(b, 3, FREE, used=0)
    ledger.close(b)  # after bill: a no-op
    ledger.settle(entry, recorded=True)
    assert not ledger._open and not ledger._entries


def test_a_pending_entry_whose_write_never_ran_expires():
    now = [0.0]
    ledger = Ledger(clock=lambda: now[0])
    ledger.bill(ledger.open(KEY), 5, FREE, used=990)  # never settled
    now[0] += PENDING_TTL - 1
    assert ledger.bill(ledger.open(KEY), 5, FREE, used=990)[0] == 5  # still counted: 990 + 5 + 5
    now[0] += 2  # the first is past the TTL; the second is not
    assert ledger.bill(ledger.open(KEY), 5, FREE, used=990)[0] == 5
    assert ledger.bill(ledger.open(KEY), 5, FREE, used=990)[0] == 0


# ── record_usage: one retry, then a log line ─────────────────────────


class Flaky(MemoryStore):
    def __init__(self, failures: list[BaseException]):
        super().__init__()
        self.failures = list(failures)
        self.calls = 0

    def record(self, user_id, key_id, period, event):
        self.calls += 1
        if self.failures:
            raise self.failures.pop(0)
        super().record(user_id, key_id, period, event)


def _failed_lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if "usage record failed" in r.getMessage()]


@pytest.fixture()
def caplog_hosted(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("papyrus.api"), "propagate", True)
    caplog.set_level(logging.INFO)
    return caplog


def test_a_first_success_is_one_call(caplog_hosted):
    store = Flaky([])
    assert record_usage(store, 1, "k", PERIOD, event(), request_id="r1") is True
    assert store.calls == 1 and len(store.events) == 1
    assert _failed_lines(caplog_hosted) == []


def test_one_failure_is_retried_once(caplog_hosted):
    store = Flaky([StoreError("OperationalError: database unavailable")])
    assert record_usage(store, 1, "k", PERIOD, event(), request_id="r1") is True
    assert store.calls == 2 and len(store.events) == 1
    assert store.periods[(1, PERIOD[0])]["pages"] == 3
    assert _failed_lines(caplog_hosted) == []


def test_two_failures_are_logged_once_and_dropped(caplog_hosted):
    failure = StoreError("OperationalError: database unavailable")
    store = Flaky([failure, failure])
    assert record_usage(store, 7, "key-id", PERIOD, event(), request_id="r9") is False
    assert store.calls == 2 and store.events == []
    lines = _failed_lines(caplog_hosted)
    assert len(lines) == 1
    assert "account=7" in lines[0] and "request_id=r9" in lines[0] and "database unavailable" in lines[0]


def test_a_commit_that_may_have_landed_is_not_retried(caplog_hosted):
    store = Flaky([CommitUnknown("OperationalError: database unavailable")])
    assert record_usage(store, 1, "k", PERIOD, event(), request_id="r1") is None
    assert store.calls == 1
    assert len(_failed_lines(caplog_hosted)) == 1


def test_a_bug_is_not_retried_and_its_text_is_not_logged(caplog_hosted):
    store = Flaky([ValueError("secret-file.pdf")])
    assert record_usage(store, 1, "k", PERIOD, event(), request_id="r1") is False
    assert store.calls == 1
    lines = _failed_lines(caplog_hosted)
    assert len(lines) == 1 and "ValueError" in lines[0]
    assert "secret-file" not in caplog_hosted.text


# ── PostgresStore: a failed commit is CommitUnknown, anything earlier is not ──


def _fake_postgres(fail_at: str):
    psycopg = pytest.importorskip("psycopg")
    from papyrus.hosted.store import PostgresStore

    store = PostgresStore("postgresql://nobody@127.0.0.1:1/none")

    class Transaction:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            if exc_type is None and fail_at == "commit":
                raise psycopg.OperationalError("server closed the connection unexpectedly")
            return False

    class Conn:
        closed = broken = False

        def transaction(self):
            return Transaction()

        def execute(self, *args):
            if fail_at == "insert":
                raise psycopg.OperationalError("server closed the connection unexpectedly")

    class Pool:
        def get(self, **kwargs):
            return Conn(), False

        def put(self, conn, **kwargs):
            pass

    store._pool = Pool()
    return store


def test_postgres_a_failed_commit_is_commit_unknown():
    store = _fake_postgres("commit")
    with pytest.raises(CommitUnknown):
        store.record(1, None, PERIOD, event())


def test_postgres_a_failure_inside_the_transaction_is_a_plain_store_error():
    store = _fake_postgres("insert")
    with pytest.raises(StoreError) as caught:
        store.record(1, None, PERIOD, event())
    assert not isinstance(caught.value, CommitUnknown)
