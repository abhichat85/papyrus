"""The hosted gate on POST /v1/*: key, requests per minute, quota, size, Free slot.

Most tests run the real API (main.py's routes, handlers and middleware) on a
fresh app with the gate installed over a MemoryStore, so the shared
``papyrus.api.main.app`` is never touched. The subprocess tests at the end
check main.py's own wiring with ``PAPYRUS_HOSTED=1``; they need psycopg, and
the last one a Postgres (``PAPYRUS_TEST_DATABASE_URL``).
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import sys
import textwrap
import threading
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest

pytest.importorskip("fastapi")

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from papyrus.api import main
from papyrus.hosted import gate as gate_module
from papyrus.hosted import install, keys
from papyrus.hosted.plans import PLANS, period_for
from papyrus.hosted.store import CachedStore, MemoryStore, StoreError, UsageEvent

ROOT = Path(__file__).resolve().parents[2]
FREE = PLANS["free"]
ERROR_KEYS = {"error", "code", "detail", "request_id"}
ORIGIN = {"Origin": "https://example.com"}


def hosted_app(store, **kwargs) -> FastAPI:
    """main.py's API on a fresh app object, with the gate installed."""
    app = FastAPI()
    app.router.routes[:] = list(main.app.router.routes)
    app.exception_handlers = dict(main.app.exception_handlers)
    app.user_middleware = list(main.app.user_middleware)
    kwargs.setdefault("prune_every", None)
    install(app, store=store, **kwargs)
    return app


class World:
    def __init__(self):
        self.store = MemoryStore()
        self.app = hosted_app(self.store)
        self.client = TestClient(self.app)
        self.user = self.store.add_user()
        self.key = keys.new_key()
        self.key_id = self.store.add_key(self.user, self.key)

    def auth(self, key: str | None = None) -> dict[str, str]:
        return {"Authorization": f"Bearer {key or self.key}"}

    def use_pages(self, pages: int, user: int | None = None) -> None:
        user = user or self.user
        period = period_for(FREE, datetime.now(UTC))
        self.store.record(user, None, period, UsageEvent("/v1/convert", "json", 1, pages, 1, 200))


@pytest.fixture()
def world() -> World:
    return World()


def _txt(content: bytes = b"hello world") -> dict:
    return {"file": ("a.txt", content, "text/plain")}


def _shape(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == ERROR_KEYS, body
    assert body["code"] == code
    assert isinstance(body["error"], str) and body["error"]
    assert body["request_id"] and body["request_id"] == response.headers["x-request-id"]
    return body


@pytest.fixture()
def no_convert(monkeypatch):
    """Fails the test if a conversion starts."""

    def refuse(*args, **kwargs):
        raise AssertionError("the converter must not run")

    monkeypatch.setattr(main._converter, "convert_bytes", refuse)


# ── the key ──────────────────────────────────────────────────────────


def test_install_marks_the_app_hosted_and_puts_the_gate_innermost(world):
    assert world.app.state.hosted is True
    # Innermost: request IDs and CORS (added by main.py) wrap the gate.
    assert len(world.app.user_middleware) == len(main.app.user_middleware) + 1
    assert world.app.user_middleware[: len(main.app.user_middleware)] == main.app.user_middleware


@pytest.mark.parametrize("path", ["/v1/convert", "/v1/detect", "/v1/inspect", "/v1/chunk", "/v1/compare"])
def test_a_missing_key_is_unauthorized(world, no_convert, path):
    _shape(world.client.post(path, files=_txt()), 401, "unauthorized")


def test_an_unknown_key_is_unauthorized(world, no_convert):
    r = world.client.post("/v1/convert", files=_txt(), headers=world.auth(keys.new_key()))
    _shape(r, 401, "unauthorized")


def test_a_non_bearer_authorization_is_unauthorized(world, no_convert):
    r = world.client.post("/v1/convert", files=_txt(), headers={"Authorization": f"Basic {world.key}"})
    _shape(r, 401, "unauthorized")


def test_a_revoked_key_is_key_revoked(world, no_convert):
    world.store.revoke_key(world.key_id)
    _shape(world.client.post("/v1/convert", files=_txt(), headers=world.auth()), 401, "key_revoked")


def test_a_revoked_key_works_inside_the_cache_window_then_is_refused(no_convert):
    now = [0.0]
    inner = MemoryStore()
    user = inner.add_user()
    key = keys.new_key()
    key_id = inner.add_key(user, key)
    client = TestClient(hosted_app(CachedStore(inner, ttl=60, clock=lambda: now[0])))
    headers = {"x-papyrus-key": key}
    assert client.post("/v1/detect", files=_txt(), headers=headers).status_code == 200
    inner.revoke_key(key_id)
    now[0] = 59
    assert client.post("/v1/detect", files=_txt(), headers=headers).status_code == 200
    now[0] = 61
    _shape(client.post("/v1/detect", files=_txt(), headers=headers), 401, "key_revoked")


class Counting(MemoryStore):
    def __init__(self):
        super().__init__()
        self.lookups = 0

    def lookup(self, key_hash):
        self.lookups += 1
        return super().lookup(key_hash)


@pytest.mark.parametrize(
    "bad",
    [
        "s3cret",
        "pap_live_short",
        "pap_test_" + "A" * 43,
        "pap_live_" + "A" * 42,
        "pap_live_" + "A" * 44,
        "pap_live_" + "A" * 42 + "-",
        "pap_live_" + "A" * 42 + "\u00e9",
        "PAP_LIVE_" + "A" * 43,
    ],
)
def test_a_malformed_key_is_refused_without_touching_the_store_or_cache(bad, no_convert):
    inner = Counting()
    cached = CachedStore(inner)
    client = TestClient(hosted_app(cached))
    r = client.post("/v1/convert", files=_txt(), headers={"x-papyrus-key": bad.encode("utf-8")})
    _shape(r, 401, "unauthorized")
    assert inner.lookups == 0 and len(cached) == 0


def test_a_well_formed_unknown_key_is_looked_up_once_then_cached(no_convert):
    inner = Counting()
    cached = CachedStore(inner)
    client = TestClient(hosted_app(cached))
    key = keys.new_key()
    for _ in range(2):
        _shape(client.post("/v1/convert", files=_txt(), headers={"x-papyrus-key": key}), 401, "unauthorized")
    assert inner.lookups == 1 and len(cached) == 1


def test_bearer_and_x_papyrus_key_are_both_accepted(world):
    assert world.client.post("/v1/convert", files=_txt(), headers=world.auth()).status_code == 200
    r = world.client.post("/v1/convert", files=_txt(), headers={"x-papyrus-key": world.key})
    assert r.status_code == 200
    assert r.json()["markdown"].strip().endswith("hello world")


def test_meta_endpoints_need_no_key(world):
    for path in ("/v1/formats", "/health", "/v1/health", "/"):
        assert world.client.get(path).status_code == 200, path


def test_cors_and_request_id_reach_gate_rejections(world):
    r = world.client.post("/v1/detect", files=_txt(), headers={**ORIGIN, "X-Request-Id": "gate-req-1"})
    body = _shape(r, 401, "unauthorized")
    assert body["request_id"] == "gate-req-1"
    assert r.headers["access-control-allow-origin"] == "*"


def test_the_engine_shared_key_and_visitor_limit_are_not_applied_when_hosted(world, monkeypatch):
    monkeypatch.setenv("PAPYRUS_API_KEY", "s3cret")
    monkeypatch.setenv("PAPYRUS_RATE_LIMIT_PER_MINUTE", "1")
    main._rate_window.clear()
    try:
        for _ in range(3):
            assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
        # The engine key is not a hosted key.
        r = world.client.post("/v1/detect", files=_txt(), headers={"x-papyrus-key": "s3cret"})
        _shape(r, 401, "unauthorized")
    finally:
        main._rate_window.clear()


# ── fail closed ──────────────────────────────────────────────────────


class Broken(MemoryStore):
    def __init__(self, fail: str):
        super().__init__()
        self.fail = fail

    def lookup(self, key_hash):
        if self.fail == "lookup":
            raise StoreError("OperationalError: database unavailable")
        return super().lookup(key_hash)

    def pages_used(self, user_id, period_start):
        if self.fail == "pages_used":
            raise StoreError("OperationalError: database unavailable")
        return super().pages_used(user_id, period_start)

    def try_slot(self):
        if self.fail == "try_slot":
            raise StoreError("OperationalError: database unavailable")
        return super().try_slot()


@pytest.mark.parametrize("fail", ["lookup", "pages_used", "try_slot"])
def test_a_store_failure_fails_closed_with_500_internal(fail, no_convert, monkeypatch, caplog):
    monkeypatch.setattr(logging.getLogger("papyrus.api"), "propagate", True)
    store = Broken(fail)
    user = store.add_user()
    key = keys.new_key()
    store.add_key(user, key)
    client = TestClient(hosted_app(store))
    r = client.post("/v1/convert", files=_txt(), headers={**ORIGIN, "Authorization": f"Bearer {key}"})
    body = _shape(r, 500, "internal")
    assert r.headers["access-control-allow-origin"] == "*"
    assert key not in r.text and key not in caplog.text
    assert body["request_id"] in caplog.text
    assert store._held == set()


def test_an_unexpected_lookup_error_also_fails_closed(no_convert):
    class Buggy(MemoryStore):
        def lookup(self, key_hash):
            raise RuntimeError("boom")

    client = TestClient(hosted_app(Buggy()))
    r = client.post("/v1/convert", files=_txt(), headers={"x-papyrus-key": keys.new_key()})
    _shape(r, 500, "internal")


# ── requests per minute, per account ─────────────────────────────────


def test_requests_per_minute_is_per_account_across_keys(world):
    second_key = keys.new_key()
    world.store.add_key(world.user, second_key)
    for i in range(FREE.requests_per_minute):
        key = world.key if i % 2 else second_key
        assert world.client.post("/v1/detect", files=_txt(), headers=world.auth(key)).status_code == 200
    r = world.client.post("/v1/detect", files=_txt(), headers=world.auth(second_key))
    _shape(r, 429, "rate_limited")
    assert 1 <= int(r.headers["retry-after"]) <= 61

    other = world.store.add_user()
    other_key = keys.new_key()
    world.store.add_key(other, other_key)
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth(other_key)).status_code == 200


def test_the_rate_comes_from_the_plan(world, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, requests_per_minute=2))
    for _ in range(2):
        assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    _shape(world.client.post("/v1/detect", files=_txt(), headers=world.auth()), 429, "rate_limited")


def test_the_window_slides(world, monkeypatch):
    now = [1000.0]
    world.app.state.hosted_gate.clock = lambda: now[0]
    monkeypatch.setitem(PLANS, "free", replace(FREE, requests_per_minute=1))
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    now[0] += 30
    r = world.client.post("/v1/detect", files=_txt(), headers=world.auth())
    _shape(r, 429, "rate_limited")
    assert int(r.headers["retry-after"]) == 31
    now[0] += 30
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200


# ── monthly pages ────────────────────────────────────────────────────


@pytest.mark.parametrize("path", ["/v1/convert", "/v1/chunk", "/v1/compare"])
def test_billable_endpoints_refuse_once_the_allowance_is_used(world, no_convert, path):
    world.use_pages(FREE.pages_per_month)
    body = _shape(world.client.post(path, files=_txt(), headers=world.auth()), 402, "quota_exceeded")
    assert f"{FREE.pages_per_month:,}" in body["error"]


def test_non_billable_endpoints_still_work_over_the_allowance(world):
    world.use_pages(FREE.pages_per_month + 5)
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    assert world.client.post("/v1/inspect", files=_txt(), headers=world.auth()).status_code == 200


def test_one_page_left_still_converts(world):
    world.use_pages(FREE.pages_per_month - 1)
    assert world.client.post("/v1/convert", files=_txt(), headers=world.auth()).status_code == 200


def test_the_allowance_comes_from_the_plan(world, no_convert, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, pages_per_month=3))
    world.use_pages(3)
    _shape(world.client.post("/v1/convert", files=_txt(), headers=world.auth()), 402, "quota_exceeded")


def test_only_this_period_counts(world):
    last_month = (date(2000, 1, 1), date(2000, 2, 1))
    world.store.record(world.user, None, last_month, UsageEvent("/v1/convert", "json", 1, 5000, 1, 200))
    assert world.client.post("/v1/convert", files=_txt(), headers=world.auth()).status_code == 200


# ── file size and per-request limits ─────────────────────────────────


def test_a_content_length_over_the_plan_limit_is_refused_before_reading(world, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, max_file_bytes=1024))
    reads = []

    async def spy(*args, **kwargs):
        reads.append(1)
        raise AssertionError("the body must not be read")

    monkeypatch.setattr(main, "_read", spy)
    r = world.client.post("/v1/convert", files=_txt(b"x" * 200_000), headers=world.auth())
    _shape(r, 413, "file_too_large")
    assert reads == []
    assert world.store._held == set()


def test_the_body_read_enforces_the_plan_limit(world, no_convert, monkeypatch):
    # Within the multipart allowance of the header check, so the read refuses it.
    monkeypatch.setitem(PLANS, "free", replace(FREE, max_file_bytes=1024))
    r = world.client.post("/v1/convert", files=_txt(b"x" * 2048), headers=world.auth())
    body = _shape(r, 413, "file_too_large")
    assert "1,024" in body["error"]
    r = world.client.post("/v1/detect", files=_txt(b"x" * 2048), headers=world.auth())
    _shape(r, 413, "file_too_large")


def test_a_file_at_the_plan_limit_is_accepted(world, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, max_file_bytes=4096))
    r = world.client.post("/v1/convert", files=_txt(b"word " * 819), headers=world.auth())
    assert r.status_code == 200, r.text


def test_conversions_run_under_the_plans_limits(world, monkeypatch):
    seen = []
    original = main._converter.convert_bytes

    def spy(data, filename, options):
        seen.append(options.limits)
        return original(data, filename, options)

    monkeypatch.setattr(main._converter, "convert_bytes", spy)
    for path in ("/v1/convert", "/v1/chunk", "/v1/compare"):
        assert world.client.post(path, files=_txt(), headers=world.auth()).status_code == 200, path
    assert len(seen) == 3
    for limits in seen:
        assert limits.max_file_bytes == FREE.max_file_bytes
        assert limits.max_pdf_pages == FREE.max_pages_per_document
        assert limits.max_slides == FREE.max_pages_per_document
        assert limits.max_seconds == main._limits.max_seconds
        assert limits is not main._limits


def test_the_gate_sets_account_plan_and_limits_on_the_request(world):
    seen = {}

    @world.app.post("/v1/_probe")
    async def probe(request: Request):
        seen.update(account=request.state.account, plan=request.state.plan, limits=request.state.limits)
        return {}

    # Routes added after the copy live on the fresh app only.
    assert world.client.post("/v1/_probe", headers=world.auth()).status_code == 200
    assert seen["account"].user_id == world.user and seen["account"].key_id == world.key_id
    assert seen["plan"] == FREE
    assert seen["limits"].max_file_bytes == FREE.max_file_bytes


# ── the Free slots ───────────────────────────────────────────────────


def test_no_free_slot_is_busy_and_takes_nothing(world, no_convert):
    held = [world.store.try_slot() for _ in range(3)]
    assert all(held) and world.store._held == {1, 2, 3}
    r = world.client.post("/v1/convert", files=_txt(), headers=world.auth())
    _shape(r, 429, "busy")
    assert r.headers["retry-after"] == "10"
    # The gate released nothing it did not take.
    assert world.store._held == {1, 2, 3}
    for lease in held:
        lease.release()


def test_detect_and_inspect_take_no_slot(world):
    held = [world.store.try_slot() for _ in range(3)]
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    assert world.client.post("/v1/inspect", files=_txt(), headers=world.auth()).status_code == 200
    for lease in held:
        lease.release()


def test_a_slot_is_held_during_the_conversion_and_released_after(world, monkeypatch):
    during = []
    original = main._converter.convert_bytes

    def spy(*args, **kwargs):
        during.append(set(world.store._held))
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", spy)
    for path in ("/v1/convert", "/v1/chunk", "/v1/compare"):
        assert world.client.post(path, files=_txt(), headers=world.auth()).status_code == 200
    assert during == [{1}, {1}, {1}]
    assert world.store._held == set()


def test_a_slot_is_released_when_the_conversion_fails(world, fixtures, monkeypatch):
    broken = (fixtures / "sample.docx").read_bytes()[:400]
    r = world.client.post("/v1/convert", files={"file": ("b.docx", broken, "x")}, headers=world.auth())
    _shape(r, 422, "parse_error")
    assert world.store._held == set()

    def boom(*args, **kwargs):
        raise RuntimeError("bug")

    monkeypatch.setattr(main._converter, "convert_bytes", boom)
    _shape(world.client.post("/v1/convert", files=_txt(), headers=world.auth()), 500, "internal")
    assert world.store._held == set()


def test_slots_only_bind_the_free_plan(world, monkeypatch):
    monkeypatch.setitem(PLANS, "team", replace(FREE, name="team"))
    team = world.store.add_user("team")
    team_key = keys.new_key()
    world.store.add_key(team, team_key)
    held = [world.store.try_slot() for _ in range(3)]
    assert world.client.post("/v1/convert", files=_txt(), headers=world.auth(team_key)).status_code == 200
    for lease in held:
        lease.release()


# ── the body arrives before a slot is taken ──────────────────────────

BOUNDARY = "XXpapyrusbound"
MULTIPART = {"content-type": f"multipart/form-data; boundary={BOUNDARY}"}
HEAD = (
    f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="file"; filename="a.txt"\r\n'
    "Content-Type: text/plain\r\n\r\n"
).encode()
TAIL = f"\r\n--{BOUNDARY}--\r\n".encode()


def _post_stream(app, path, body, headers):
    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t", timeout=30) as c:
            return await c.post(path, content=body, headers=headers)

    return asyncio.run(go())


def test_a_slow_upload_holds_no_slot_while_it_arrives(world, monkeypatch):
    ticks, during = [], []
    original = main._converter.convert_bytes

    def spy(*args, **kwargs):
        during.append(set(world.store._held))
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", spy)

    async def body():
        yield HEAD
        for _ in range(3):
            await asyncio.sleep(0.05)
            ticks.append(set(world.store._held))
            yield b"hello world "
        yield TAIL

    r = _post_stream(world.app, "/v1/convert", body(), {**MULTIPART, "x-papyrus-key": world.key})
    assert r.status_code == 200, r.text
    assert "hello world" in r.json()["markdown"]
    assert ticks == [set(), set(), set()]
    assert during == [{1}]
    assert world.store._held == set()


def test_a_chunked_body_over_the_cap_is_refused_without_reading_it_all(world, no_convert, monkeypatch):
    from papyrus.hosted.gate import MULTIPART_ALLOWANCE

    monkeypatch.setitem(PLANS, "free", replace(FREE, max_file_bytes=1024))
    sent = []

    async def body():
        # No Content-Length: httpx streams a generator chunked.
        yield HEAD
        for _ in range(200):
            sent.append(1)
            yield b"x" * 16384

    r = _post_stream(world.app, "/v1/convert", body(), {**MULTIPART, "x-papyrus-key": world.key})
    _shape(r, 413, "file_too_large")
    assert len(sent) * 16384 <= 1024 + MULTIPART_ALLOWANCE + 2 * 16384
    assert len(sent) < 200
    assert world.store._held == set()


def test_an_upload_past_the_deadline_is_refused_and_takes_no_slot(world, no_convert):
    world.app.state.hosted_gate.upload_deadline = 0.2

    async def body():
        yield HEAD
        await asyncio.sleep(1.0)
        yield b"late" + TAIL

    r = _post_stream(world.app, "/v1/convert", body(), {**MULTIPART, "x-papyrus-key": world.key})
    body_json = _shape(r, 400, "bad_request")
    assert "too slow" in body_json["error"]
    assert world.store._held == set()


def test_the_upload_deadline_defaults_to_a_minute(world):
    from papyrus.hosted.gate import UPLOAD_DEADLINE

    assert UPLOAD_DEADLINE == 60.0 and world.app.state.hosted_gate.upload_deadline == 60.0


def test_a_buffered_body_reaches_every_slot_taking_endpoint(world):
    for path in ("/v1/convert", "/v1/chunk", "/v1/compare"):
        r = world.client.post(
            path, files=_txt(b"buffered body text"), data={"chunk_size": "300"}, headers=world.auth()
        )
        assert r.status_code == 200, (path, r.text)
        assert "buffered body text" in r.text
    assert world.store._held == set()


# ── install ──────────────────────────────────────────────────────────


def test_install_without_a_store_uses_the_cached_postgres_store(monkeypatch):
    from papyrus.hosted import gate

    made = []

    class FakePostgres(MemoryStore):
        def __init__(self, dsn):
            super().__init__()
            made.append(dsn)

    monkeypatch.setattr(gate, "PostgresStore", FakePostgres)
    monkeypatch.setenv("DATABASE_URL", "postgresql://example.invalid/db")
    app = hosted_app(None)
    store = app.state.hosted_store
    assert made == ["postgresql://example.invalid/db"]
    assert isinstance(store, CachedStore) and isinstance(store.inner, FakePostgres)
    assert store._ttl == 60


def test_install_after_the_app_started_is_refused(world):
    world.client.get("/health")
    with pytest.raises(RuntimeError):
        install(world.app, store=MemoryStore(), prune_every=None)


class CountingPrune(MemoryStore):
    def __init__(self, fail: bool = False, block: threading.Event | None = None):
        super().__init__()
        self.prunes = 0
        self.fail = fail
        self.block = block

    def prune(self, before):
        self.prunes += 1
        if self.block is not None:
            self.block.wait(10)
        if self.fail:
            raise StoreError("OperationalError: database unavailable")
        return super().prune(before)


def _pruning_world(store: MemoryStore, now: list[float]) -> tuple[TestClient, dict[str, str]]:
    app = hosted_app(store, prune_every=gate_module.PRUNE_EVERY)
    app.state.hosted_gate.clock = lambda: now[0]
    user = store.add_user()
    key = keys.new_key()
    store.add_key(user, key)
    return TestClient(app), {"Authorization": f"Bearer {key}"}


def test_requests_prune_old_usage_at_most_once_an_hour():
    assert gate_module.PRUNE_EVERY == 3600
    store = CountingPrune()
    now = [1000.0]
    client, auth = _pruning_world(store, now)
    user = store.add_user()
    period = period_for(FREE, datetime.now(UTC))
    old = datetime.now(UTC) - timedelta(days=91)
    recent = datetime.now(UTC) - timedelta(days=1)
    store.record(user, None, period, UsageEvent("/v1/convert", "json", 1, 1, 1, 200, at=old))
    store.record(user, None, period, UsageEvent("/v1/convert", "json", 1, 1, 1, 200, at=recent))
    assert store.prunes == 0  # nothing at install: no thread, no timer
    assert client.post("/v1/detect", files=_txt(), headers=auth).status_code == 200
    assert store.prunes == 1  # the first request prunes, before its response
    assert [e["at"] for e in store.events if e["at"] in (old, recent)] == [recent]
    store.record(user, None, period, UsageEvent("/v1/convert", "json", 1, 1, 1, 200, at=old))
    now[0] += 3599
    client.post("/v1/detect", files=_txt(), headers=auth)
    assert store.prunes == 1  # not again within the hour
    now[0] += 2
    client.post("/v1/detect", files=_txt(), headers=auth)
    assert store.prunes == 2
    assert old not in [e["at"] for e in store.events]


def test_a_failing_prune_is_logged_and_never_fails_the_request(monkeypatch, caplog):
    monkeypatch.setattr(logging.getLogger("papyrus.api"), "propagate", True)
    caplog.set_level(logging.WARNING)
    store = CountingPrune(fail=True)
    client, auth = _pruning_world(store, [0.0])
    r = client.post("/v1/convert", files=_txt(), headers=auth)
    assert r.status_code == 200
    assert store.prunes == 1
    assert "hosted prune failed (OperationalError: database unavailable)" in caplog.text


def test_a_slow_prune_holds_a_request_at_most_its_bound(monkeypatch, caplog):
    monkeypatch.setattr(logging.getLogger("papyrus.api"), "propagate", True)
    caplog.set_level(logging.WARNING)
    monkeypatch.setattr(gate_module, "PRUNE_WAIT", 0.2)
    release = threading.Event()
    store = CountingPrune(block=release)
    client, auth = _pruning_world(store, [0.0])
    try:
        started = time.monotonic()
        r = client.post("/v1/detect", files=_txt(), headers=auth)
        elapsed = time.monotonic() - started
        assert r.status_code == 200
        assert elapsed < 2.0
        assert "hosted prune still running" in caplog.text
    finally:
        release.set()


# ── main.py's wiring, in a subprocess ────────────────────────────────


def _run(script: str, env: dict[str, str]) -> dict:
    child_env = {k: v for k, v in os.environ.items() if not k.startswith("PAPYRUS_")}
    child_env.pop("DATABASE_URL", None)
    child_env.update(env)
    child_env["PYTHONPATH"] = str(ROOT / "src")
    done = subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        env=child_env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def test_main_installs_the_gate_when_hosted_and_fails_closed_without_a_database():
    pytest.importorskip("psycopg")
    out = _run(
        """
        import json, sys
        from fastapi.testclient import TestClient
        from papyrus.api.main import app
        c = TestClient(app)
        r = c.post("/v1/convert", files={"file": ("a.txt", b"hi", "text/plain")},
                   headers={"x-papyrus-key": "pap_live_" + "0" * 43, "Origin": "https://e.com"})
        print(json.dumps({
            "hosted": app.state.hosted,
            "status": r.status_code,
            "body": r.json(),
            "cors": r.headers.get("access-control-allow-origin"),
            "rid": r.headers.get("x-request-id"),
            "nokey": c.post("/v1/convert", files={"file": ("a.txt", b"hi", "text/plain")}).status_code,
            "health": c.get("/health").status_code,
            "formats": c.get("/v1/formats").status_code,
        }))
        """,
        {"PAPYRUS_HOSTED": "1", "DATABASE_URL": "postgresql://nobody@127.0.0.1:1/none?connect_timeout=2"},
    )
    assert out["hosted"] is True
    assert out["status"] == 500 and out["body"]["code"] == "internal"
    assert set(out["body"]) == ERROR_KEYS and out["body"]["request_id"] == out["rid"]
    assert "127.0.0.1" not in json.dumps(out["body"]) and "nobody" not in json.dumps(out["body"])
    assert out["cors"] == "*"
    assert out["nokey"] == 401
    assert out["health"] == 200 and out["formats"] == 200


def test_main_converts_with_a_real_key_against_postgres(conn, database_url):
    conn.execute("truncate users, api_keys, usage_periods, usage_events restart identity cascade")
    user = conn.execute("insert into users (plan) values ('free') returning id").fetchone()[0]
    key = keys.new_key()
    conn.execute(
        "insert into api_keys (user_id, name, prefix, key_hash) values (%s, 'test', %s, %s)",
        (user, keys.display_prefix(key), keys.hash_key(key)),
    )
    out = _run(
        """
        import json, os
        from fastapi.testclient import TestClient
        from papyrus.api.main import app
        c = TestClient(app)
        files = {"file": ("a.txt", b"hello hosted", "text/plain")}
        ok = c.post("/v1/convert", files=files, headers={"Authorization": "Bearer " + os.environ["K"]})
        busy_free = app.state.hosted_store.try_slot()
        print(json.dumps({
            "status": ok.status_code,
            "markdown": ok.json().get("markdown"),
            "slot_free_after": busy_free is not None,
        }))
        if busy_free:
            busy_free.release()
        """,
        {"PAPYRUS_HOSTED": "1", "DATABASE_URL": database_url, "K": key},
    )
    assert out["status"] == 200 and "hello hosted" in out["markdown"]
    assert out["slot_free_after"] is True


def test_a_slot_is_held_until_a_threaded_conversion_finishes(world, monkeypatch):
    """Conversion runs off the event loop; the slot must cover the whole thread.

    Meanwhile the loop stays free (health answers), and the lease is released
    only once the worker thread has returned, never while it still runs.
    """
    import threading

    started, release = threading.Event(), threading.Event()
    original = main._converter.convert_bytes

    def slow(*args, **kwargs):
        started.set()
        release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", slow)
    statuses: list[int] = []
    with TestClient(world.app) as shared:
        worker = threading.Thread(
            target=lambda: statuses.append(
                shared.post("/v1/convert", files=_txt(), headers=world.auth()).status_code
            )
        )
        worker.start()
        try:
            assert started.wait(5)
            began = time.perf_counter()
            assert shared.get("/v1/health").status_code == 200
            assert time.perf_counter() - began < 2, "health waited behind the conversion"
            assert world.store._held == {1}, "the slot must be held while the thread runs"
        finally:
            release.set()
            worker.join(10)
    assert statuses == [200]
    assert world.store._held == set()
