"""Page refusal, timeouts, billing and usage recording through the real API.

The app is main.py's routes on a fresh app with the gate over a MemoryStore
(see test_gate.py). The gate records usage before it returns the response,
so the store is up to date when a request returns; the tests that care
about ordering drive the app over raw ASGI.
"""

from __future__ import annotations

import io
import logging
import re
import threading
import time
import zipfile
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import anyio
import httpx
import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from papyrus.api import main
from papyrus.hosted import gate as gate_module
from papyrus.hosted import keys
from papyrus.hosted.plans import PLANS, period_for
from papyrus.hosted.store import MemoryStore, StoreError, UsageEvent

from .test_gate import World, _shape, _txt, hosted_app

FREE = PLANS["free"]
LINE = re.compile(
    r"^account=(?P<account>\S+) key=(?P<key>\S+) endpoint=(?P<endpoint>\S+) status=(?P<status>\d+) "
    r"pages=(?P<pages>\d+) ms=(?P<ms>\d+) request_id=(?P<rid>\S+)$"
)


@pytest.fixture()
def world() -> World:
    return World()


@pytest.fixture()
def logs(caplog, monkeypatch):
    monkeypatch.setattr(logging.getLogger("papyrus.api"), "propagate", True)
    caplog.set_level(logging.INFO, logger="papyrus.api")
    return caplog


def request_lines(caplog) -> list[re.Match]:
    return [m for r in caplog.records if (m := LINE.match(r.getMessage()))]


def _pdf(pages: int) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    for n in range(pages):
        doc.new_page().insert_text((72, 72), f"Page {n + 1} of the quarterly report.")
    data = doc.tobytes()
    doc.close()
    return data


def _words(n: int) -> dict:
    return {"file": ("notes.txt", ("word " * n).encode(), "text/plain")}


def period_pages(world: World) -> int:
    return world.store.pages_used(world.user, period_for(FREE, datetime.now(UTC))[0])


class Spy:
    """Wraps the converter: counts calls, optionally changes the result."""

    def __init__(self, monkeypatch, change=None):
        self.calls = 0
        self.original = main._converter.convert_bytes
        self.change = change
        monkeypatch.setattr(main._converter, "convert_bytes", self)

    def __call__(self, *args, **kwargs):
        self.calls += 1
        result = self.original(*args, **kwargs)
        if self.change:
            self.change(result)
        return result


# ── refusing documents over the plan's pages per document ────────────


def test_a_zip_of_three_20_page_pdfs_is_refused_before_converting(world, monkeypatch):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in ("q1.pdf", "q2.pdf", "q3.pdf"):
            archive.writestr(name, _pdf(20))
    spy = Spy(monkeypatch)
    r = world.client.post(
        "/v1/convert",
        files={"file": ("reports.zip", buffer.getvalue(), "application/zip")},
        headers=world.auth(),
    )
    body = _shape(r, 413, "too_many_pages")
    assert "60" in body["error"] and "50" in body["error"]
    assert spy.calls == 0
    assert period_pages(world) == 0
    [event] = world.store.events
    assert event["pages"] == 0 and event["status"] == 413 and event["format"] == "zip"


@pytest.mark.parametrize("path", ["/v1/convert", "/v1/chunk", "/v1/compare"])
def test_every_billable_endpoint_refuses_a_long_pdf_before_converting(world, monkeypatch, path):
    spy = Spy(monkeypatch)
    r = world.client.post(
        path, files={"file": ("long.pdf", _pdf(51), "application/pdf")}, headers=world.auth()
    )
    _shape(r, 413, "too_many_pages")
    assert spy.calls == 0


def test_a_pdf_at_the_limit_converts(world, monkeypatch):
    # A small limit keeps the conversion quick; the rule is the same at 50.
    monkeypatch.setitem(PLANS, "free", replace(FREE, max_pages_per_document=4))
    r = world.client.post(
        "/v1/convert", files={"file": ("ok.pdf", _pdf(4), "application/pdf")}, headers=world.auth()
    )
    assert r.status_code == 200, r.text
    assert r.headers["x-papyrus-pages"] == "4"
    r = world.client.post(
        "/v1/convert", files={"file": ("long.pdf", _pdf(5), "application/pdf")}, headers=world.auth()
    )
    _shape(r, 413, "too_many_pages")


def test_an_uncountable_document_the_parser_truncates_is_refused_and_billed_zero(world, monkeypatch):
    # count_pages and the parser disagree (stage 1: PDFs with leading junk):
    # no count, so the conversion runs under the plan's limits and truncates.
    monkeypatch.setattr(main, "count_pages", lambda data, filename: None)
    monkeypatch.setitem(PLANS, "free", replace(FREE, max_pages_per_document=3))  # quick to convert
    spy = Spy(monkeypatch)
    r = world.client.post(
        "/v1/convert", files={"file": ("long.pdf", _pdf(6), "application/pdf")}, headers=world.auth()
    )
    _shape(r, 413, "too_many_pages")
    assert spy.calls == 1
    assert "x-papyrus-pages" not in r.headers
    assert period_pages(world) == 0
    assert [e["pages"] for e in world.store.events] == [0]


def test_a_conversion_stopped_by_the_time_budget_is_a_timeout_billed_zero(world, monkeypatch):
    Spy(monkeypatch, change=lambda result: setattr(result, "stopped_early", True))
    for path in ("/v1/convert", "/v1/chunk", "/v1/compare"):
        _shape(world.client.post(path, files=_words(2000), headers=world.auth()), 504, "timeout")
    assert period_pages(world) == 0
    assert [(e["pages"], e["status"]) for e in world.store.events] == [(0, 504)] * 3
    assert world.store.periods[(world.user, period_for(FREE, datetime.now(UTC))[0])]["requests"] == 3


def test_preflight_and_check_do_nothing_when_not_hosted(monkeypatch):
    monkeypatch.setattr(main, "count_pages", lambda data, filename: 10_000)
    Spy(monkeypatch, change=lambda result: setattr(result, "truncated", True))
    r = TestClient(main.app).post("/v1/convert", files=_words(10))
    assert r.status_code == 200, r.text  # the engine as before: no refusal


# ── billing a success ────────────────────────────────────────────────


def test_a_successful_docx_is_billed_and_recorded_once(world, fixtures):
    data = (fixtures / "sample.docx").read_bytes()
    r = world.client.post("/v1/convert", files={"file": ("sample.docx", data, "x")}, headers=world.auth())
    assert r.status_code == 200, r.text
    billed = int(r.headers["x-papyrus-pages"])
    assert billed >= 1
    [event] = world.store.events
    assert event["pages"] == billed
    assert event["status"] == 200
    assert event["endpoint"] == "/v1/convert"
    assert event["format"] == "docx"
    assert event["bytes"] == len(data)
    assert event["key_id"] == world.key_id
    assert event["duration_ms"] >= 0
    assert set(event) == {
        "user_id",
        "key_id",
        "at",
        "endpoint",
        "format",
        "bytes",
        "pages",
        "duration_ms",
        "status",
    }
    assert period_pages(world) == billed
    assert world.key_id in world.store.last_used


@pytest.mark.parametrize("path", ["/v1/convert", "/v1/chunk", "/v1/compare"])
def test_every_billable_endpoint_reports_and_records_the_billed_pages(world, path):
    r = world.client.post(path, files=_words(1200), headers=world.auth())
    assert r.status_code == 200, r.text
    assert r.headers["x-papyrus-pages"] == "3"
    assert period_pages(world) == 3


def test_the_header_carries_the_billed_pages_not_the_counted_ones(world):
    world.use_pages(FREE.pages_per_month - 2)
    r = world.client.post("/v1/convert", files=_words(2500), headers=world.auth())  # 5 pages
    assert r.status_code == 200
    assert r.headers["x-papyrus-pages"] == "2"
    assert period_pages(world) == FREE.pages_per_month
    _shape(world.client.post("/v1/convert", files=_words(10), headers=world.auth()), 402, "quota_exceeded")


def test_non_billable_endpoints_record_a_call_with_no_pages(world):
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    assert world.client.post("/v1/inspect", files=_txt(), headers=world.auth()).status_code == 200
    assert [(e["endpoint"], e["pages"], e["format"]) for e in world.store.events] == [
        ("/v1/detect", 0, "text"),
        ("/v1/inspect", 0, "text"),
    ]
    assert period_pages(world) == 0


def test_failed_calls_record_no_pages_but_count_a_request(world, fixtures):
    broken = (fixtures / "sample.docx").read_bytes()[:400]
    r = world.client.post("/v1/convert", files={"file": ("b.docx", broken, "x")}, headers=world.auth())
    _shape(r, 422, "parse_error")
    world.use_pages(FREE.pages_per_month)
    _shape(world.client.post("/v1/convert", files=_txt(), headers=world.auth()), 402, "quota_exceeded")
    statuses = [(e["status"], e["pages"]) for e in world.store.events]
    assert (422, 0) in statuses and (402, 0) in statuses


def test_an_unhandled_error_is_recorded_as_a_500(world, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("bug")

    monkeypatch.setattr(main._converter, "convert_bytes", boom)
    _shape(world.client.post("/v1/convert", files=_txt(), headers=world.auth()), 500, "internal")
    # Recorded before the 500 went out: no thread left running behind it.
    assert [(e["status"], e["pages"]) for e in world.store.events] == [(500, 0)]


def test_rate_limited_and_unknown_key_requests_write_nothing(world, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, requests_per_minute=1))
    assert world.client.post("/v1/detect", files=_txt(), headers=world.auth()).status_code == 200
    _shape(world.client.post("/v1/detect", files=_txt(), headers=world.auth()), 429, "rate_limited")
    _shape(
        world.client.post("/v1/detect", files=_txt(), headers=world.auth(keys.new_key())), 401, "unauthorized"
    )
    assert len(world.store.events) == 1


# ── the database failing ─────────────────────────────────────────────


class FailingRecord(MemoryStore):
    calls = 0

    def record(self, *args, **kwargs):
        FailingRecord.calls += 1
        raise StoreError("OperationalError: database unavailable")


def test_a_record_failing_twice_leaves_the_response_alone_and_logs_once(logs):
    FailingRecord.calls = 0
    store = FailingRecord()
    user = store.add_user()
    key = keys.new_key()
    store.add_key(user, key)
    client = TestClient(hosted_app(store))
    r = client.post("/v1/convert", files=_words(600), headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200 and "word" in r.json()["markdown"]
    assert r.headers["x-papyrus-pages"] == "2"
    assert FailingRecord.calls == 2
    failed = [rec.getMessage() for rec in logs.records if "usage record failed" in rec.getMessage()]
    assert len(failed) == 1
    assert key not in logs.text


# ── the request log line ─────────────────────────────────────────────


def test_one_log_line_per_request_without_the_key_or_filename(world, logs):
    files = {"file": ("merger-plan-acme.txt", b"word " * 600, "text/plain")}
    r = world.client.post("/v1/convert", files=files, headers=world.auth())
    assert r.status_code == 200
    [line] = request_lines(logs)
    assert line["account"] == str(world.user)
    assert line["key"] == keys.display_prefix(world.key)
    assert line["endpoint"] == "/v1/convert"
    assert line["status"] == "200" and line["pages"] == "2"
    assert line["rid"] == r.headers["x-request-id"]
    assert world.key not in logs.text
    assert "merger-plan-acme" not in logs.text


def test_refusals_get_a_line_too(world, logs):
    _shape(world.client.post("/v1/convert", files=_txt()), 401, "unauthorized")
    _shape(
        world.client.post("/v1/convert", files=_txt(), headers=world.auth(keys.new_key())),
        401,
        "unauthorized",
    )
    lines = request_lines(logs)
    assert [(m["account"], m["key"], m["status"], m["pages"]) for m in lines] == [("-", "-", "401", "0")] * 2


def test_unusual_usage_is_logged_once_a_day(world, logs, monkeypatch):
    monkeypatch.setitem(PLANS, "free", replace(FREE, pages_per_month=30))  # threshold: 3 pages a day
    today = [date(2026, 12, 5)]
    world.app.state.hosted_gate.today = lambda: today[0]

    def unusual() -> list[str]:
        return [r.getMessage() for r in logs.records if r.getMessage().startswith("unusual_usage")]

    for _ in range(3):
        assert world.client.post("/v1/convert", files=_words(1000), headers=world.auth()).status_code == 200
    assert unusual() == [f"unusual_usage account={world.user} pages_today=4"]
    today[0] = date(2026, 12, 6)
    for _ in range(2):
        world.client.post("/v1/convert", files=_words(1000), headers=world.auth())
    assert unusual()[1:] == [f"unusual_usage account={world.user} pages_today=4"]


# ── recording happens before the response is sent, bounded ─────────


def _asgi(world: World, path: str = "/v1/convert") -> list[str]:
    """Drive the app over raw ASGI; return what was sent, in order, with timings."""
    request = httpx.Request("POST", f"http://testserver{path}", files=_txt(), headers=world.auth())
    body = request.read()
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(k.lower().encode(), v.encode()) for k, v in request.headers.items()],
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    sent = {"done": False}
    order: list[str] = world.order

    async def receive():
        if not sent["done"]:
            sent["done"] = True
            return {"type": "http.request", "body": body, "more_body": False}
        await anyio.sleep_forever()

    async def send(message):
        if message["type"] == "http.response.start":
            order.append(f"start {message['status']}")
        if message["type"] == "http.response.body" and not message.get("more_body", False):
            order.append("response sent")

    anyio.run(world.app, scope, receive, send)
    return order


def test_usage_is_recorded_before_the_response_is_sent(world):
    assert gate_module.RECORD_WAIT == 2.0
    world.order = []
    original = world.store.record

    def record(*args, **kwargs):
        original(*args, **kwargs)
        world.order.append("recorded")

    world.store.record = record
    assert _asgi(world) == ["recorded", "start 200", "response sent"]
    assert world.store.events[-1]["pages"] == 1


def test_a_slow_usage_write_delays_the_response_at_most_the_bound(world, logs):
    world.order = []
    release = threading.Event()
    original = world.store.record

    def slow(*args, **kwargs):
        release.wait(10)  # far past the 2 s bound
        original(*args, **kwargs)
        world.order.append("recorded")

    world.store.record = slow
    started = time.monotonic()
    try:
        order = _asgi(world)
        elapsed = time.monotonic() - started
        assert order == ["start 200", "response sent"]
        assert gate_module.RECORD_WAIT <= elapsed < gate_module.RECORD_WAIT + 1.5
        waited = [r.getMessage() for r in logs.records if "usage record still running" in r.getMessage()]
        assert len(waited) == 1
        assert world.key not in waited[0] and "a.txt" not in waited[0]
        assert "endpoint=/v1/convert request_id=" in waited[0]
    finally:
        release.set()
    # The write carries on in the background and lands.
    deadline = time.monotonic() + 5
    while "recorded" not in world.order and time.monotonic() < deadline:
        time.sleep(0.01)
    assert world.order[-1] == "recorded"
    assert world.store.events[-1]["status"] == 200


def test_an_unhandled_error_is_recorded_before_the_500_is_sent(world, monkeypatch):
    world.order = []
    original = world.store.record

    def record(*args, **kwargs):
        original(*args, **kwargs)
        world.order.append("recorded")

    def boom(*args, **kwargs):
        raise RuntimeError("bug")

    world.store.record = record
    monkeypatch.setattr(main._converter, "convert_bytes", boom)
    assert _asgi(world) == ["recorded", "start 500", "response sent"]


# ── a response the platform has already timed out ────────────────────


def _slow_conversion(world: World, monkeypatch, seconds: float) -> None:
    """The converter advances the gate's fake clock by ``seconds``."""
    now = [1000.0]
    world.app.state.hosted_gate.clock = lambda: now[0]
    original = main._converter.convert_bytes

    def slow(*args, **kwargs):
        now[0] += seconds
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", slow)


def test_a_response_past_the_platform_timeout_bills_0_and_records_a_504(world, monkeypatch):
    world.app.state.hosted_gate.request_timeout = 600.0
    _slow_conversion(world, monkeypatch, 591)  # within 10 s of Cloud Run's 600 s
    r = world.client.post("/v1/convert", files=_words(1200), headers=world.auth())
    _shape(r, 504, "timeout")
    assert "x-papyrus-pages" not in r.headers
    assert period_pages(world) == 0
    assert [(e["status"], e["pages"]) for e in world.store.events] == [(504, 0)]


def test_a_response_before_the_margin_is_billed_as_usual(world, monkeypatch):
    world.app.state.hosted_gate.request_timeout = 600.0
    _slow_conversion(world, monkeypatch, 589)
    r = world.client.post("/v1/convert", files=_words(1200), headers=world.auth())
    assert r.status_code == 200 and r.headers["x-papyrus-pages"] == "3"
    assert period_pages(world) == 3


def test_without_papyrus_request_timeout_there_is_no_guard(world, monkeypatch):
    monkeypatch.delenv("PAPYRUS_REQUEST_TIMEOUT", raising=False)
    assert gate_module._request_timeout() is None
    assert world.app.state.hosted_gate.request_timeout is None
    _slow_conversion(world, monkeypatch, 10_000)
    r = world.client.post("/v1/convert", files=_words(1200), headers=world.auth())
    assert r.status_code == 200 and r.headers["x-papyrus-pages"] == "3"


@pytest.mark.parametrize(("value", "expected"), [("600", 600.0), (" 600 ", 600.0), ("0", None), ("x", None)])
def test_papyrus_request_timeout_is_read_from_the_environment(monkeypatch, value, expected):
    monkeypatch.setenv("PAPYRUS_REQUEST_TIMEOUT", value)
    assert gate_module._request_timeout() == expected
    assert gate_module.Gate(MemoryStore(), main._limits).request_timeout == expected


# ── two requests for the last pages at once ──────────────────────────


def test_two_concurrent_requests_bill_at_most_what_was_left(world, monkeypatch):
    world.use_pages(FREE.pages_per_month - 2)
    barrier = threading.Barrier(2, timeout=20)
    original = main._converter.convert_bytes

    def both_counted(*args, **kwargs):
        barrier.wait()  # both have passed the quota check with 2 pages left
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", both_counted)
    assert world.client.get("/health").status_code == 200  # build the app before the threads race
    results: list[httpx.Response] = []

    def call():
        results.append(world.client.post("/v1/convert", files=_words(2500), headers=world.auth()))

    threads = [threading.Thread(target=call) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert [r.status_code for r in results] == [200, 200]
    billed = sorted(int(r.headers["x-papyrus-pages"]) for r in results)
    assert all(b <= 2 for b in billed)  # each at most what was left at its count
    assert sum(billed) <= 2  # and, in one process, together too
    assert period_pages(world) <= FREE.pages_per_month
    _shape(world.client.post("/v1/convert", files=_words(10), headers=world.auth()), 402, "quota_exceeded")


# ── /v1/formats and retention ────────────────────────────────────────


def test_formats_reports_the_plans_file_size_when_hosted(world, monkeypatch):
    monkeypatch.setattr(main._limits, "max_file_bytes", 123_456_789)
    assert world.client.get("/v1/formats").json()["max_file_bytes"] == FREE.max_file_bytes
    assert TestClient(main.app).get("/v1/formats").json()["max_file_bytes"] == 123_456_789


def test_usage_events_are_kept_90_days():
    assert timedelta(days=90) == gate_module.USAGE_RETENTION
    store = MemoryStore()
    user = store.add_user()
    period = period_for(FREE, datetime.now(UTC))
    now = datetime.now(UTC)
    for age in (89, 91):
        store.record(
            user, None, period, UsageEvent("/v1/convert", "pdf", 1, 1, 1, 200, at=now - timedelta(days=age))
        )
    assert store.prune(now - gate_module.USAGE_RETENTION) == 1
    assert [e["at"] for e in store.events] == [now - timedelta(days=89)]


# ── against Postgres ─────────────────────────────────────────────────


def test_billing_and_recording_against_postgres(conn, database_url):
    from papyrus.hosted.store import CachedStore, PostgresStore

    conn.execute("truncate users, api_keys, usage_periods, usage_events restart identity cascade")
    user = conn.execute("insert into users (plan) values ('free') returning id").fetchone()[0]
    key = keys.new_key()
    key_id = conn.execute(
        "insert into api_keys (user_id, name, prefix, key_hash) values (%s, 'test', %s, %s)"
        " returning id::text",
        (user, keys.display_prefix(key), keys.hash_key(key)),
    ).fetchone()[0]
    period = period_for(FREE, datetime.now(UTC))
    conn.execute(
        "insert into usage_periods (user_id, period_start, period_end, pages, requests)"
        " values (%s, %s, %s, %s, 0)",
        (user, period[0], period[1], FREE.pages_per_month - 2),
    )
    store = CachedStore(PostgresStore(database_url))
    try:
        client = TestClient(hosted_app(store))
        auth = {"Authorization": f"Bearer {key}"}
        ok = client.post("/v1/convert", files=_words(2500), headers=auth)  # 5 pages, 2 left
        assert ok.status_code == 200 and ok.headers["x-papyrus-pages"] == "2"
        long = client.post(
            "/v1/convert", files={"file": ("l.pdf", _pdf(51), "application/pdf")}, headers=auth
        )
        assert long.status_code == 402  # the allowance is used up now
        rows = conn.execute(
            "select key_id::text, endpoint, format, pages, status from usage_events order by id"
        ).fetchall()
        assert rows == [(key_id, "/v1/convert", "text", 2, 200), (key_id, "/v1/convert", None, 0, 402)]
        assert conn.execute(
            "select pages, requests from usage_periods where user_id = %s", (user,)
        ).fetchone() == (FREE.pages_per_month, 2)
        assert conn.execute("select last_used_at is not null from api_keys").fetchone()[0] is True
    finally:
        store.close()
