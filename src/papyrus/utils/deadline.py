"""A time budget for one conversion.

A hosted engine has to answer before its platform gives up on the request
(60 s on the demo's Cloud Run service). Worse, a conversion keeps running
after the platform has given up, so one oversized PDF can tie up a worker
for minutes and stall everyone queued behind it.

`budget()` opens a window for the whole conversion — including every file
inside an archive — and the loops that do the expensive work (PDF pages,
archive members) check `expired()` and stop early with a warning. Stopping
between pages keeps the output well formed: it is simply shorter.

With no budget set (the default, `PAPYRUS_MAX_SECONDS` unset or 0),
`expired()` is always False and nothing changes.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_deadline: ContextVar[float | None] = ContextVar("papyrus_deadline", default=None)
# Whether a loop stopped early inside the current conversion, and how many
# budget() blocks are open (the flag belongs to the outermost one).
_stopped: ContextVar[bool] = ContextVar("papyrus_stopped", default=False)
_open: ContextVar[int] = ContextVar("papyrus_budget_depth", default=0)


@contextmanager
def budget(seconds: float) -> Iterator[None]:
    """Limit everything inside the block to `seconds` of wall time.

    Nested calls keep the outer deadline, so a file converted from inside an
    archive spends the archive's budget rather than starting a fresh one.
    The outermost block also starts and ends with `stopped()` False, so one
    conversion's flag never leaks into the next.
    """
    outermost = _open.get() == 0
    open_token = _open.set(_open.get() + 1)
    stopped_token = _stopped.set(False) if outermost else None
    deadline_token = (
        _deadline.set(time.monotonic() + seconds) if seconds > 0 and _deadline.get() is None else None
    )
    try:
        yield
    finally:
        if deadline_token is not None:
            _deadline.reset(deadline_token)
        if stopped_token is not None:
            _stopped.reset(stopped_token)
        _open.reset(open_token)


def expired() -> bool:
    deadline = _deadline.get()
    return deadline is not None and time.monotonic() >= deadline


def mark_stopped() -> None:
    """Record that a loop stopped early because the budget ran out."""
    _stopped.set(True)


def stopped() -> bool:
    """True once `mark_stopped()` has been called inside the current budget() block."""
    return _stopped.get()
