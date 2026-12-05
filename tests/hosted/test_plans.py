"""The Free plan and its monthly period."""

from __future__ import annotations

import dataclasses
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from papyrus.hosted.plans import PLANS, Plan, period_for

FREE = PLANS["free"]


def test_free_plan_values():
    assert Plan("free", 1000, 10 * 1024 * 1024, 50, 10, 5) == FREE
    assert FREE.pages_per_month == 1000
    assert FREE.max_file_bytes == 10 * 1024 * 1024
    assert FREE.max_pages_per_document == 50
    assert FREE.requests_per_minute == 10
    assert FREE.max_keys == 5
    assert set(PLANS) == {"free"}


def test_plan_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        FREE.pages_per_month = 5  # type: ignore[misc]


def test_period_last_minute_of_the_year():
    now = datetime(2026, 12, 31, 23, 59, tzinfo=UTC)
    assert period_for(FREE, now) == (date(2026, 12, 1), date(2027, 1, 1))


def test_period_first_minute_of_the_year():
    now = datetime(2027, 1, 1, 0, 0, tzinfo=UTC)
    assert period_for(FREE, now) == (date(2027, 1, 1), date(2027, 2, 1))


def test_period_is_utc():
    # 23:30 on 31 Jan in UTC-5 is already February in UTC.
    now = datetime(2027, 1, 31, 23, 30, tzinfo=timezone(timedelta(hours=-5)))
    assert period_for(FREE, now) == (date(2027, 2, 1), date(2027, 3, 1))


def test_period_naive_is_read_as_utc():
    assert period_for(FREE, datetime(2027, 2, 28, 12, 0)) == (date(2027, 2, 1), date(2027, 3, 1))
