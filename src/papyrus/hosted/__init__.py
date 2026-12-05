"""Papyrus Dev (hosted) support: API keys, plans and the usage store.

Off unless ``PAPYRUS_HOSTED=1``. Importing this package loads no database
driver; only creating a :class:`~papyrus.hosted.store.PostgresStore` does.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from . import keys, plans, store
from .plans import PLANS, Plan, period_for
from .store import (
    Account,
    CachedStore,
    CommitUnknown,
    HostedStore,
    MemoryStore,
    PostgresStore,
    SlotLease,
    StoreError,
    UsageEvent,
)

if TYPE_CHECKING:
    from fastapi import FastAPI


def install(app: FastAPI, store: HostedStore | None = None, **kwargs: Any) -> None:
    """Put the hosted gate on ``app``; see :func:`papyrus.hosted.gate.install`.

    The gate (and the web framework it needs) is imported only here, so the
    store and keys stay usable from scripts without loading the API.
    """
    from .gate import install as _install

    _install(app, store, **kwargs)


__all__ = [
    "PLANS",
    "Account",
    "CachedStore",
    "CommitUnknown",
    "HostedStore",
    "MemoryStore",
    "Plan",
    "PostgresStore",
    "SlotLease",
    "StoreError",
    "UsageEvent",
    "install",
    "keys",
    "period_for",
    "plans",
    "store",
]
