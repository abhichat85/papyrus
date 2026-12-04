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


@contextmanager
def budget(seconds: float) -> Iterator[None]:
    """Limit everything inside the block to `seconds` of wall time.

    Nested calls keep the outer deadline, so a file converted from inside an
    archive spends the archive's budget rather than starting a fresh one.
    """
    if seconds <= 0 or _deadline.get() is not None:
        yield
        return
    token = _deadline.set(time.monotonic() + seconds)
    try:
        yield
    finally:
        _deadline.reset(token)


def expired() -> bool:
    deadline = _deadline.get()
    return deadline is not None and time.monotonic() >= deadline
