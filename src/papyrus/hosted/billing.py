"""What a request is billed, and recording it.

- :func:`billed` — ``min(pages, pages per document, pages left)``, never
  below zero.
- :class:`Ledger` — pages this process has billed that an account's count
  (``pages_used``, read at the quota check) may not include yet, so two
  requests for the last pages of an allowance at once split what was left
  instead of each getting all of it. Across processes the count alone
  bounds each request; going slightly over is accepted (design §6.4).
- :func:`record_usage` — ``store.record`` with exactly one retry, and only
  when the failed attempt wrote nothing; then one log line with no key and
  no file data, and the usage is dropped (errs toward not charging).
"""

from __future__ import annotations

import itertools
import logging
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from .plans import Plan
from .store import CommitUnknown, HostedStore, StoreError, UsageEvent

log = logging.getLogger("papyrus.api.hosted")

#: An account's pages in one period: ``(user_id, period_start)``.
LedgerKey = tuple[int, date]
#: Seconds after which a still-pending entry is taken as abandoned (its
#: write never ran: the task was cancelled, say). A write runs before the
#: response, or within moments of it when it outlasts the gate's wait, so
#: this is far past any real one.
PENDING_TTL = 600.0


def billed(pages: int, plan: Plan, used: int) -> int:
    """Pages to bill for a conversion of ``pages`` when ``used`` are already used."""
    return max(0, min(pages, plan.max_pages_per_document, plan.pages_per_month - used))


@dataclass(eq=False)
class _Entry:
    pages: int
    #: When it was billed (the ledger's clock).
    at: float
    #: The tick at which its record finished; ``None`` while it is pending.
    recorded: int | None = None


@dataclass(frozen=True)
class Token:
    """One request's place in the ledger, taken just before its count is read."""

    key: LedgerKey
    tick: int


@dataclass(frozen=True)
class Billed:
    """A billed amount waiting for its record; hand it back to :meth:`Ledger.settle`."""

    key: LedgerKey
    entry: _Entry


class Ledger:
    """Pages billed by this process that a request's count may not have seen.

    A request takes a :class:`Token` *before* reading ``pages_used``. When it
    is billed, every entry still being recorded, or whose record finished
    after that token, is added to its count: those pages may be missing from
    what it read. Entries recorded before the token are already in the count
    (the read came later) and are not added twice. Counting an entry the read
    did include only bills less, the safe direction.

    Entries are dropped once no open request could still need them, so the
    ledger stays as small as the requests in flight; a pending entry whose
    write never finished is dropped after :data:`PENDING_TTL`. Thread-safe.
    """

    def __init__(self, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._ticks = itertools.count(1)
        self._open: dict[LedgerKey, Counter[int]] = {}
        self._entries: dict[LedgerKey, list[_Entry]] = {}

    def open(self, key: LedgerKey) -> Token:
        with self._lock:
            tick = next(self._ticks)
            self._open.setdefault(key, Counter())[tick] += 1
        return Token(key, tick)

    def close(self, token: Token) -> None:
        """Forget an open request that was not billed (refused, failed). Idempotent."""
        with self._lock:
            self._close(token)
            self._prune(token.key)

    def bill(self, token: Token, pages: int, plan: Plan, used: int) -> tuple[int, Billed | None]:
        """Bill ``pages`` against ``used`` (read after ``token``) and close the token."""
        with self._lock:
            self._prune(token.key)  # drop expired entries before counting them
            unseen = sum(
                e.pages
                for e in self._entries.get(token.key, ())
                if e.recorded is None or e.recorded > token.tick
            )
            amount = billed(pages, plan, used + unseen)
            entry: Billed | None = None
            if amount > 0:
                item = _Entry(amount, self._clock())
                self._entries.setdefault(token.key, []).append(item)
                entry = Billed(token.key, item)
            self._close(token)
            self._prune(token.key)
        return amount, entry

    def settle(self, billed: Billed, *, recorded: bool) -> None:
        """The record finished: written (or maybe written), or dropped."""
        with self._lock:
            entries = self._entries.get(billed.key, [])
            if recorded:
                billed.entry.recorded = next(self._ticks)
            elif billed.entry in entries:
                entries.remove(billed.entry)
            self._prune(billed.key)

    # under the lock
    def _close(self, token: Token) -> None:
        ticks = self._open.get(token.key)
        if ticks and ticks[token.tick] > 0:
            ticks[token.tick] -= 1
            if ticks[token.tick] == 0:
                del ticks[token.tick]
            if not ticks:
                del self._open[token.key]

    def _prune(self, key: LedgerKey) -> None:
        ticks = self._open.get(key)
        oldest = min(ticks) if ticks else None
        stale = self._clock() - PENDING_TTL
        kept = [
            e
            for e in self._entries.get(key, ())
            if (e.recorded is None and e.at > stale)
            or (e.recorded is not None and oldest is not None and e.recorded > oldest)
        ]
        if kept:
            self._entries[key] = kept
        else:
            self._entries.pop(key, None)


def record_usage(
    store: HostedStore,
    user_id: int,
    key_id: str | None,
    period: tuple[date, date],
    event: UsageEvent,
    *,
    request_id: str = "",
) -> bool | None:
    """Record one request's usage: ``True`` written, ``False`` dropped, ``None`` unknown.

    Retried once, and only after a plain :class:`StoreError`: the store
    raises that when nothing was written — no connection could be had, or a
    statement failed inside the transaction and Postgres rolled it back — so
    a second attempt cannot charge twice. A failed commit
    (:class:`CommitUnknown`) may have landed and is never retried; nor is
    anything that is not a store failure (a bug would fail the same way).
    Whatever is not written is logged once and dropped: an uncounted request
    rather than a delayed or failed one.
    """
    reason = ""
    for attempt in (1, 2):
        try:
            store.record(user_id, key_id, period, event)
            return True
        except CommitUnknown as exc:
            _log_failure(user_id, event, request_id, f"{exc}; may have been recorded")
            return None
        except StoreError as exc:
            reason = str(exc)  # already free of the host, user and connection string
            if attempt == 1:
                continue
        except Exception as exc:
            # Its text could carry anything; only the type is logged.
            reason = type(exc).__name__
        break
    _log_failure(user_id, event, request_id, reason)
    return False


def _log_failure(user_id: int, event: UsageEvent, request_id: str, reason: str) -> None:
    log.warning(
        "usage record failed (%s) account=%d endpoint=%s status=%d pages=%d request_id=%s",
        reason,
        user_id,
        event.endpoint,
        event.status,
        event.pages,
        request_id,
    )
