"""Papyrus Dev (hosted) support: API keys, plans and the usage store.

Off unless ``PAPYRUS_HOSTED=1``. Importing this package loads no database
driver; only creating a :class:`~papyrus.hosted.store.PostgresStore` does.
"""

from __future__ import annotations

from . import keys, plans, store
from .plans import PLANS, Plan, period_for
from .store import (
    Account,
    CachedStore,
    HostedStore,
    MemoryStore,
    PostgresStore,
    SlotLease,
    StoreError,
    UsageEvent,
)

__all__ = [
    "PLANS",
    "Account",
    "CachedStore",
    "HostedStore",
    "MemoryStore",
    "Plan",
    "PostgresStore",
    "SlotLease",
    "StoreError",
    "UsageEvent",
    "keys",
    "period_for",
    "plans",
    "store",
]
