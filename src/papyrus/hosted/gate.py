"""The hosted gate on ``POST /v1/*`` (design §6.4 steps 1-3).

In order, for every ``POST /v1/*``:

1. The key (``Authorization: Bearer`` or ``x-papyrus-key``): missing,
   malformed or unknown → ``401 unauthorized``; revoked → ``401 key_revoked``.
   A malformed key never reaches the store or its cache.
2. Requests per minute, per account, per process → ``429 rate_limited``
   with ``Retry-After``.
3. Billable endpoints only: pages used this period ≥ the plan's allowance
   → ``402 quota_exceeded``.
4. ``Content-Length`` past the plan's file size (plus a multipart
   allowance) → ``413 file_too_large``. The body read in ``main._read``
   enforces the exact limit through ``request.state.limits``.
5. Billable endpoints on the Free plan: the whole body is read and buffered
   first, capped at the plan's file size plus the multipart allowance (also
   for chunked bodies: ``413 file_too_large`` the moment it is passed) and
   within :data:`UPLOAD_DEADLINE` seconds (else ``400 bad_request``), then
   replayed to the endpoint. Only then is a service-wide Free slot taken, or
   ``429 busy`` with ``Retry-After: 10``, so a slow upload never holds one.
   A slot taken is always released.

Then ``request.state.account``, ``.plan`` and ``.limits`` are set and the
endpoint runs. Any store failure answers ``500 internal``: a request is
never served on a key, quota or slot that could not be checked.

After the endpoint (design §6.4 steps 5-6):

- A 2xx from a billable endpoint is billed
  :func:`~papyrus.hosted.billing.billed` pages — what the endpoint counted in
  ``X-Papyrus-Pages``, capped by the plan's pages per document and by what
  was left at the quota check (less what this process billed meanwhile, see
  :class:`~papyrus.hosted.billing.Ledger`) — and ``X-Papyrus-Pages`` is
  rewritten to that number. Anything else bills 0.
- Every request that passed the rate limit on a known endpoint is recorded
  (``usage_events`` row, ``usage_periods`` requests + 1 and pages + billed)
  in the threadpool **before** the response is returned — on Cloud Run's
  request-based billing nothing runs once the response is sent — waiting
  at most :data:`RECORD_WAIT` seconds. A write still running then finishes
  in the background and a log line says so. With the hourly prune below,
  one request an hour can wait up to :data:`RECORD_WAIT` +
  :data:`PRUNE_WAIT` seconds on the database; no other waits longer than
  :data:`RECORD_WAIT`. One retry, then a log line. Rate-limited and
  unauthenticated requests write nothing, so a flood of them costs no
  database writes.
- With ``PAPYRUS_REQUEST_TIMEOUT`` set (the platform's request timeout, 600
  on Cloud Run), a request that reaches the gate's billing within
  :data:`TIMEOUT_MARGIN` seconds of it is answered and recorded as
  ``504 timeout`` and bills 0: the platform has already sent the client its
  own 504, so nobody receives the result. Unset, there is no such guard.
- At most once every :data:`PRUNE_EVERY` seconds per process, a request
  also deletes ``usage_events`` older than :data:`USAGE_RETENTION` (in the
  threadpool, waiting at most :data:`PRUNE_WAIT` seconds, never failing
  the request). No background thread: nothing would run it between
  requests on Cloud Run.
- One log line per request: ``account= key= endpoint= status= pages= ms=
  request_id=`` (the key's display prefix only; never a file name), and
  ``unusual_usage account= pages_today=`` once a day per process when a Free
  account's pages today pass three times its daily share of the allowance.

Every value comes from the account's :class:`~papyrus.hosted.plans.Plan`.
"""

from __future__ import annotations

import dataclasses
import inspect
import logging
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any

import anyio
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import ClientDisconnect, Request
from starlette.responses import Response

from papyrus.config import Limits

from .billing import Billed, Ledger, Token, record_usage
from .keys import hash_key, is_well_formed, read_key
from .plans import Plan, period_for
from .store import Account, CachedStore, HostedStore, PostgresStore, SlotLease, StoreError, UsageEvent

if TYPE_CHECKING:
    from fastapi import FastAPI

# A child of the API's logger, so lines show under a bare uvicorn.
log = logging.getLogger("papyrus.api.hosted")

#: Endpoints that convert, bill pages and need a Free slot.
BILLABLE = frozenset({"/v1/convert", "/v1/chunk", "/v1/compare"})
#: Endpoints whose calls are recorded. Any other path is client-chosen text
#: and never reaches the usage tables.
RECORDED = BILLABLE | {"/v1/detect", "/v1/inspect"}
#: A Free account whose pages today pass this many days' share of its
#: monthly allowance (``pages_per_month / 30``) is logged as unusual.
UNUSUAL_DAILY_SHARES = 3
#: ``Content-Length`` covers the whole multipart body, not just the file, so
#: the early check allows this much on top of the plan's file size; the body
#: read enforces the exact limit.
MULTIPART_ALLOWANCE = 64 * 1024
#: Seconds a slot-taking request has to send its whole body.
UPLOAD_DEADLINE = 60.0
#: Seconds a client is told to wait when every Free slot is taken.
BUSY_RETRY_AFTER = 10
#: ``usage_events`` older than this are deleted, from the request path, at
#: most once every :data:`PRUNE_EVERY` seconds per process.
USAGE_RETENTION = timedelta(days=90)
PRUNE_EVERY = 3600.0
#: Seconds a response waits for its usage write before returning anyway.
RECORD_WAIT = 2.0
#: Seconds a request waits for the hourly prune before carrying on.
PRUNE_WAIT = 2.0
#: How close (seconds) to the platform's request timeout a response counts
#: as one the platform has already answered with its own 504.
TIMEOUT_MARGIN = 10.0


def _request_timeout() -> float | None:
    """``PAPYRUS_REQUEST_TIMEOUT``: the platform's request timeout in seconds, or ``None``."""
    value = os.environ.get("PAPYRUS_REQUEST_TIMEOUT", "").strip()
    try:
        seconds = float(value)
    except ValueError:
        return None
    return seconds if seconds > 0 else None


# anyio 4.1 renamed ``cancellable`` to ``abandon_on_cancel``.
_ABANDON = (
    "abandon_on_cancel"
    if "abandon_on_cancel" in inspect.signature(anyio.to_thread.run_sync).parameters
    else "cancellable"
)


async def _bounded(work: Callable[[], object], seconds: float) -> bool:
    """Run ``work`` in the threadpool, waiting at most ``seconds``.

    ``True`` when it finished in time. Otherwise the thread is left to
    finish in the background (its result is dropped) and ``False``.
    """
    with anyio.move_on_after(seconds):
        await anyio.to_thread.run_sync(work, **{_ABANDON: True})
        return True
    return False


def _error(status: int, code: str, message: str, request: Request, headers: dict[str, str] | None = None):
    # Imported here: main.py imports this package, and the error shape is its.
    from papyrus.api.main import _error_response

    return _error_response(status, code, message, request, headers=headers)


def _internal(request: Request, what: str, exc: BaseException) -> Response:
    # StoreError text is already free of the host, user and connection
    # string; anything else could carry anything, so only its type is logged.
    reason = str(exc) if isinstance(exc, StoreError) else type(exc).__name__
    log.error("hosted %s failed (%s) request_id=%s", what, reason, getattr(request.state, "request_id", ""))
    return _error(500, "internal", "Internal error.", request)


def _safe(text: str) -> str:
    """A path as one log token: no spaces, newlines or escapes."""
    return "".join(ch if ch.isprintable() and not ch.isspace() else f"\\x{ord(ch):02x}" for ch in text)


def _pages_header(response: Response) -> int:
    value = response.headers.get("x-papyrus-pages", "")
    return int(value) if value.isdigit() else 0


@dataclasses.dataclass
class _Call:
    """What the gate learns about one request on its way through."""

    path: str
    at: datetime
    started: float
    #: ``Gate.clock`` at entry, for the platform-timeout guard.
    entered: float = 0.0
    account: Account | None = None
    period: tuple[date, date] | None = None
    #: Pages used this period, read at the quota check (billable endpoints).
    used: int = 0
    token: Token | None = None
    #: Passed the rate limit and nothing failed in the store: write a usage row.
    recordable: bool = False


class Gate:
    """The middleware's state: the store, the engine's base limits, the rate windows,
    the billing ledger and today's pages per account."""

    def __init__(self, store: HostedStore, limits: Limits, *, clock: Callable[[], float] = time.monotonic):
        self.store = store
        self.limits = limits
        self.clock = clock
        self.today: Callable[[], date] = lambda: datetime.now(UTC).date()
        self.upload_deadline = UPLOAD_DEADLINE
        self.ledger = Ledger()
        self._windows: dict[int, deque[float]] = {}
        self._lock = threading.Lock()
        self._day: date | None = None
        self._pages_today: dict[int, int] = {}
        self._flagged: set[int] = set()
        #: Seconds between prunes from the request path; ``None``: never.
        self.prune_every: float | None = PRUNE_EVERY
        #: The platform's request timeout (``PAPYRUS_REQUEST_TIMEOUT``); ``None``: no guard.
        self.request_timeout: float | None = _request_timeout()
        self._pruned_at: float | None = None

    # -- checks ---------------------------------------------------------------

    def _rate_limited(self, account: Account) -> int | None:
        """Seconds to wait, or ``None`` and the request is counted."""
        per_minute = account.plan.requests_per_minute
        now = self.clock()
        with self._lock:
            window = self._windows.setdefault(account.user_id, deque())
            while window and now - window[0] >= 60:
                window.popleft()
            if len(window) >= per_minute:
                return max(1, int(60 - (now - window[0])) + 1)
            window.append(now)
            if len(self._windows) > 50_000:
                for stale in [u for u, w in self._windows.items() if not w or now - w[-1] >= 60]:
                    self._windows.pop(stale, None)
        return None

    def limits_for(self, plan: Plan) -> Limits:
        """The engine's limits with the plan's file size and pages per document."""
        return dataclasses.replace(
            self.limits,
            max_file_bytes=plan.max_file_bytes,
            max_pdf_pages=plan.max_pages_per_document,
            max_slides=plan.max_pages_per_document,
        )

    # -- the middleware -------------------------------------------------------

    async def __call__(self, request: Request, call_next: Any) -> Response:
        if request.method != "POST" or not request.url.path.startswith("/v1/"):
            return await call_next(request)
        call = _Call(
            path=request.url.path, at=datetime.now(UTC), started=time.perf_counter(), entered=self.clock()
        )
        try:
            try:
                response = await self._handle(request, call_next, call)
            except Exception:
                # The request-ID middleware turns this into a 500; record it
                # as one before that response goes out.
                work = self._finish(request, call, 500, 0, None)
                if work is not None:
                    await self._record(work, request, call)
                await self._maybe_prune()
                raise
            if self._past_platform_timeout(call):
                # The platform has already sent the client its own 504: bill
                # nothing for a result nobody receives, and record a 504.
                response = _error(
                    504, "timeout", "The request ran past the service's request timeout.", request
                )
            status = response.status_code
            pages, entry = 0, None
            if call.token is not None and call.account is not None and 200 <= status < 300:
                counted = _pages_header(response)
                pages, entry = self.ledger.bill(call.token, counted, call.account.plan, call.used)
                response.headers["x-papyrus-pages"] = str(pages)
            work = self._finish(request, call, status, pages, entry)
            if work is not None:
                # Before the response is returned: on Cloud Run nothing runs
                # after it is sent. Bounded, so the database never holds it long.
                await self._record(work, request, call)
            await self._maybe_prune()
            return response
        finally:
            if call.token is not None:
                self.ledger.close(call.token)  # a no-op once billed

    def _past_platform_timeout(self, call: _Call) -> bool:
        timeout = self.request_timeout
        return timeout is not None and self.clock() - call.entered >= timeout - TIMEOUT_MARGIN

    async def _record(self, work: Callable[[], None], request: Request, call: _Call) -> None:
        """The usage write, waited for at most :data:`RECORD_WAIT` seconds."""
        if await _bounded(work, RECORD_WAIT):
            return
        # The request's own log line (with the account) shares the request ID.
        log.warning(
            "usage record still running after %gs, finishing in the background endpoint=%s request_id=%s",
            RECORD_WAIT,
            _safe(call.path),
            getattr(request.state, "request_id", ""),
        )

    async def _maybe_prune(self) -> None:
        """Delete expired usage events, at most once every :attr:`prune_every` seconds."""
        if self.prune_every is None:
            return
        now = self.clock()
        with self._lock:
            if self._pruned_at is not None and now - self._pruned_at < self.prune_every:
                return
            self._pruned_at = now
        if not await _bounded(self._prune_once, PRUNE_WAIT):
            log.warning("hosted prune still running after %gs, finishing in the background", PRUNE_WAIT)

    def _prune_once(self) -> None:
        try:
            removed = self.store.prune(datetime.now(UTC) - USAGE_RETENTION)
            if removed:
                log.info("hosted prune removed %d usage events", removed)
        except Exception as exc:
            reason = str(exc) if isinstance(exc, StoreError) else type(exc).__name__
            log.warning("hosted prune failed (%s)", reason)

    def _finish(
        self, request: Request, call: _Call, status: int, pages: int, entry: Billed | None
    ) -> Callable[[], None] | None:
        """Log the request; return the usage write to run before the response, if any."""
        ms = int((time.perf_counter() - call.started) * 1000)
        request_id = getattr(request.state, "request_id", "")
        account = call.account
        log.info(
            "account=%s key=%s endpoint=%s status=%d pages=%d ms=%d request_id=%s",
            account.user_id if account else "-",
            account.key_prefix if account else "-",
            _safe(call.path),
            status,
            pages,
            ms,
            request_id,
        )
        if account is not None and pages > 0:
            self._count_today(account, pages)
        if account is None or not call.recordable or call.path not in RECORDED:
            if entry is not None:
                self.ledger.settle(entry, recorded=False)
            return None
        usage = getattr(request.state, "hosted_usage", None) or (0, None)
        event = UsageEvent(
            endpoint=call.path,
            format=usage[1],
            bytes=usage[0],
            pages=pages,
            duration_ms=ms,
            status=status,
            at=call.at,
        )
        period = call.period or period_for(account.plan, call.at)

        def work() -> None:
            outcome: bool | None = None
            try:
                outcome = record_usage(
                    self.store, account.user_id, account.key_id, period, event, request_id=request_id
                )
            finally:
                if entry is not None:
                    # Unknown (a commit that may have landed) counts as recorded:
                    # later requests are billed less, never more.
                    self.ledger.settle(entry, recorded=outcome is not False)

        return work

    def _count_today(self, account: Account, pages: int) -> None:
        """Track this process's billed pages per account today; flag unusual use once a day.

        In process, from the billed amounts, so it costs no query. With
        several instances each sees its own share, so the signal can come
        late or not at all for traffic spread thin — fine for a heuristic
        log line; the allowance itself is enforced from the database.
        """
        plan = account.plan
        if plan.name != "free":
            return
        today = self.today()
        with self._lock:
            if today != self._day:
                self._day, self._pages_today, self._flagged = today, {}, set()
            total = self._pages_today.get(account.user_id, 0) + pages
            self._pages_today[account.user_id] = total
            flag = (
                total > UNUSUAL_DAILY_SHARES * plan.pages_per_month / 30
                and account.user_id not in self._flagged
            )
            if flag:
                self._flagged.add(account.user_id)
        if flag:
            log.warning("unusual_usage account=%d pages_today=%d", account.user_id, total)

    async def _handle(self, request: Request, call_next: Any, call: _Call) -> Response:
        path = call.path
        billable = path in BILLABLE

        # 1. The key.
        key = read_key(request.headers)
        if key is None:
            return _error(401, "unauthorized", "Missing API key.", request)
        if not is_well_formed(key):
            return _error(401, "unauthorized", "Unknown API key.", request)
        try:
            account = await run_in_threadpool(self.store.lookup, hash_key(key))
        except Exception as exc:
            return _internal(request, "key lookup", exc)
        if account is None:
            return _error(401, "unauthorized", "Unknown API key.", request)
        if account.revoked:
            return _error(401, "key_revoked", "This API key has been revoked.", request)
        plan = account.plan
        call.account = account

        # 2. Requests per minute, per account.
        retry = self._rate_limited(account)
        if retry is not None:
            return _error(
                429,
                "rate_limited",
                f"More than {plan.requests_per_minute} requests a minute — try again in {retry} seconds.",
                request,
                headers={"retry-after": str(retry)},
            )

        call.recordable = True
        call.period = period_for(plan, call.at)

        # 3. This period's pages (billable endpoints only). The ledger token
        # is taken before the read: see billing.Ledger.
        if billable:
            start, end = call.period
            call.token = self.ledger.open((account.user_id, start))
            try:
                used = await run_in_threadpool(self.store.pages_used, account.user_id, start)
            except Exception as exc:
                call.recordable = False
                return _internal(request, "quota check", exc)
            call.used = used
            if used >= plan.pages_per_month:
                return _error(
                    402,
                    "quota_exceeded",
                    f"This account has used its {plan.pages_per_month:,} pages for this period; "
                    f"the allowance resets on {end.isoformat()} (UTC).",
                    request,
                )

        # 4. The declared size.
        declared = request.headers.get("content-length", "")
        if declared.isdigit() and int(declared) > plan.max_file_bytes + MULTIPART_ALLOWANCE:
            return _error(
                413, "file_too_large", f"File exceeds the {plan.max_file_bytes:,}-byte limit.", request
            )

        request.state.account = account
        request.state.plan = plan
        request.state.limits = self.limits_for(plan)

        # 5. A Free slot for conversions, once the body is all here.
        lease: SlotLease | None = None
        if billable and plan.name == "free":
            refused = await self._buffer_body(request, plan)
            if refused is not None:
                return refused
            try:
                lease = await run_in_threadpool(self.store.try_slot)
            except Exception as exc:
                call.recordable = False
                return _internal(request, "slot", exc)
            if lease is None:
                return _error(
                    429,
                    "busy",
                    f"Every Free conversion slot is in use — try again in {BUSY_RETRY_AFTER} seconds.",
                    request,
                    headers={"retry-after": str(BUSY_RETRY_AFTER)},
                )
        try:
            return await call_next(request)
        finally:
            if lease is not None:
                await _release(lease)

    async def _buffer_body(self, request: Request, plan: Plan) -> Response | None:
        """Read the whole body, capped and against the deadline; ``None`` when it is in.

        The buffered bytes are handed to the endpoint the way Starlette's own
        ``Request.body()`` does it: ``BaseHTTPMiddleware`` replays a request's
        ``_body`` to the app downstream (``_CachedRequest.wrapped_receive``).
        ``body()`` itself has no cap or deadline, hence this loop.
        """
        cap = plan.max_file_bytes + MULTIPART_ALLOWANCE
        buffer = bytearray()
        try:
            with anyio.fail_after(self.upload_deadline):
                async for piece in request.stream():
                    buffer.extend(piece)
                    if len(buffer) > cap:
                        return _error(
                            413,
                            "file_too_large",
                            f"File exceeds the {plan.max_file_bytes:,}-byte limit.",
                            request,
                        )
        except TimeoutError:
            return _error(
                400,
                "bad_request",
                f"Upload too slow: the request body must arrive within {self.upload_deadline:g} seconds.",
                request,
            )
        except ClientDisconnect:
            return _error(400, "bad_request", "The client disconnected during the upload.", request)
        request._body = bytes(buffer)
        return None


async def _release(lease: SlotLease) -> None:
    """Release off the event loop, even when the request was cancelled."""
    try:
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(lease.release)
    finally:
        # Idempotent: a no-op after the release above, the release itself if
        # that never ran. A lease must never outlive its request.
        lease.release()


# -- install -------------------------------------------------------------------


def install(
    app: FastAPI,
    store: HostedStore | None = None,
    *,
    limits: Limits | None = None,
    prune_every: float | None = PRUNE_EVERY,
) -> None:
    """Put the gate on ``app``'s ``POST /v1/*``.

    ``store`` defaults to ``CachedStore(PostgresStore(DATABASE_URL))``.
    ``limits`` are the engine's base limits (``Limits()`` by default); each
    request gets a copy with the plan's file size and pages per document.
    ``prune_every`` is the least number of seconds between usage prunes run
    from requests; ``None`` never prunes.

    The gate is added innermost, inside every middleware already added and
    any added later, so request IDs and CORS reach its refusals whatever
    order the app registers them in. It must run before the app starts.
    """
    if app.middleware_stack is not None:
        raise RuntimeError("install the hosted gate before the app starts serving")
    if store is None:
        store = CachedStore(PostgresStore(os.environ["DATABASE_URL"]), ttl=60)
    gate = Gate(store, limits if limits is not None else Limits())
    gate.prune_every = prune_every
    app.user_middleware.append(Middleware(BaseHTTPMiddleware, dispatch=gate))
    app.state.hosted = True
    app.state.hosted_store = store
    app.state.hosted_gate = gate
