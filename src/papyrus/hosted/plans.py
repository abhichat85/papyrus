"""Papyrus Dev plans. The Free plan is the only one in 1.0."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime


@dataclass(frozen=True)
class Plan:
    name: str
    pages_per_month: int
    max_file_bytes: int
    max_pages_per_document: int
    requests_per_minute: int
    max_keys: int


PLANS: dict[str, Plan] = {
    "free": Plan("free", 1000, 10 * 1024 * 1024, 50, 10, 5),
}


def period_for(plan: Plan, now: datetime) -> tuple[date, date]:
    """The billing period holding ``now``: ``(start, end)``, end exclusive.

    Free resets on the 1st of each month, UTC. A naive ``now`` is read as UTC.
    """
    now = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    start = date(now.year, now.month, 1)
    end = date(now.year + 1, 1, 1) if now.month == 12 else date(now.year, now.month + 1, 1)
    return start, end
