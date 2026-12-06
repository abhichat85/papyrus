"""Papyrus HTTP API.

Stateless by construction: a request carries a file in, a conversion goes
out, and nothing is written to disk. That is a security property, not an
omission — Papyrus is meant to run inside someone else's network on
documents they will not send anywhere.
"""

from __future__ import annotations

import hmac
import io
import json
import logging
import os
import re
import sys
import time
import traceback
import uuid
import zipfile
from collections import deque
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from papyrus import __version__
from papyrus.api.schemas import (
    ERROR_CODES,
    ChunkResponse,
    CompareResponse,
    ConvertResponse,
    DetectResponse,
    ErrorResponse,
    FormatsResponse,
    InspectResponse,
)
from papyrus.chunking import to_jsonl
from papyrus.config import ConvertOptions, Limits
from papyrus.converter import ConversionResult, Converter
from papyrus.detect import detect
from papyrus.errors import PapyrusError, UnsupportedFormatError
from papyrus.formats import listing
from papyrus.naming import bundle_stem
from papyrus.pages import billable_pages, count_pages, estimate_pages
from papyrus.registry import default_registry
from papyrus.utils.files import safe_name

logger = logging.getLogger("papyrus.api")


class _StderrHandler(logging.StreamHandler):  # type: ignore[type-arg]
    """Writes to whatever sys.stderr is at emit time."""

    def __init__(self) -> None:
        logging.Handler.__init__(self)

    @property
    def stream(self):  # type: ignore[override]
        return sys.stderr


def _configure_logging() -> None:
    """Make the per-request line visible under a bare uvicorn.

    Nothing in a real deployment configures logging, so INFO would fall to
    Python's last-resort handler and vanish. Idempotent.
    """
    if logger.handlers:
        return
    handler = _StderrHandler()
    handler._papyrus = True  # type: ignore[attr-defined]
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


_configure_logging()

_ERROR_STATUSES = {
    400: "Bad request: a malformed or invalid request.",
    401: "Missing or wrong API key.",
    413: "File or document too large.",
    415: "Unsupported file format.",
    422: "The file could not be parsed, or a resource guard tripped.",
    429: "Rate limited; see Retry-After.",
    500: "Internal error.",
}

app = FastAPI(
    title="Papyrus",
    version=__version__,
    summary="Universal document ingestion — any file in, agent-ready Markdown out.",
    # Served by the routes under "API docs" below, which hide them on a keyed
    # engine and pin the Swagger UI and ReDoc assets to exact versions.
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    responses={
        status: {"model": ErrorResponse, "description": text} for status, text in _ERROR_STATUSES.items()
    },
)


def _openapi() -> dict[str, Any]:
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi

    schema = get_openapi(title=app.title, version=app.version, summary=app.summary, routes=app.routes)
    # Validation failures are 400 in the one error shape, so FastAPI's own
    # 422 HTTPValidationError is replaced by the declared ErrorResponse.
    components = schema.get("components", {}).get("schemas", {})
    components.pop("HTTPValidationError", None)
    components.pop("ValidationError", None)
    ref = {"$ref": "#/components/schemas/ErrorResponse"}
    for path in schema["paths"].values():
        for operation in path.values():
            operation["responses"]["422"] = {
                "description": _ERROR_STATUSES[422],
                "content": {"application/json": {"schema": ref}},
            }
    app.openapi_schema = schema
    return schema


app.openapi = _openapi  # type: ignore[method-assign]

_registry = default_registry()
_converter = Converter(registry=_registry)
_limits = Limits()

# Conversion is CPU-bound and synchronous. Run on the event loop it would
# stall every other request — /health included — for as long as one
# document takes, so every heavy call goes through `run_in_threadpool`.
#
# The await is deliberately not abandon-on-cancel: if the request is
# cancelled, the endpoint still waits for its thread to return. The hosted
# gate releases a Free slot in a `finally` around the endpoint, so a slot is
# held exactly as long as its conversion actually runs — never released
# while a worker thread is still burning CPU, and never leaked. The time
# budget (`Limits.max_seconds`) is opened inside the converter, in the
# worker thread, so its semantics are unchanged.


# ── deployment guards ────────────────────────────────────────────────
#
# Both are off unless configured, so local and self-hosted use is
# unchanged. A hosted demo sets them so the engine — where the compute
# bill grows — cannot be called around the web proxy's limits:
#
#   PAPYRUS_API_KEY                 every POST to /v1/* must carry it in
#                                   `x-papyrus-key`
#   PAPYRUS_RATE_LIMIT_PER_MINUTE   requests per visitor per minute
#
# The visitor is the address the proxy reports in `x-papyrus-client`, but
# only alongside a valid key; otherwise anyone could claim a new identity
# per request, so the connection's own address is used. The window is per
# process, which is why the deployment also caps how many processes run.
#
# With PAPYRUS_HOSTED=1 (Papyrus Dev) neither applies to /v1/*: the hosted
# gate (papyrus.hosted.gate) checks per-account keys and plan limits instead.

_rate_window: dict[str, deque[float]] = {}


@app.middleware("http")
async def deployment_guards(request: Request, call_next: Any) -> Response:
    if request.method != "POST" or not request.url.path.startswith("/v1/"):
        return await call_next(request)
    if getattr(request.app.state, "hosted", False):
        return await call_next(request)

    key = os.environ.get("PAPYRUS_API_KEY", "")
    keyed = False
    if key:
        offered = request.headers.get("x-papyrus-key", "")
        if not hmac.compare_digest(offered.encode(), key.encode()):
            return _error_response(401, "unauthorized", "Missing or wrong API key.", request)
        keyed = True

    per_minute = int(os.environ.get("PAPYRUS_RATE_LIMIT_PER_MINUTE", "0") or 0)
    if per_minute > 0:
        visitor = (request.headers.get("x-papyrus-client") if keyed else None) or (
            request.client.host if request.client else "unknown"
        )
        now = time.monotonic()
        window = _rate_window.setdefault(visitor, deque())
        while window and now - window[0] >= 60:
            window.popleft()
        if len(window) >= per_minute:
            retry = max(1, int(60 - (now - window[0])) + 1)
            return _error_response(
                429,
                "rate_limited",
                f"Too many conversions — try again in {retry} seconds.",
                request,
                headers={"retry-after": str(retry)},
            )
        window.append(now)
        if len(_rate_window) > 50_000:
            # Forget visitors whose window has emptied, so memory stays flat.
            for stale in [v for v, w in _rate_window.items() if not w or now - w[-1] >= 60]:
                _rate_window.pop(stale, None)

    return await call_next(request)


# ── request IDs and the one error shape ──────────────────────────────
#
# Every response carries X-Request-Id, and every non-2xx body is
# {"error", "code", "detail", "request_id"}. The request-ID middleware is
# added after the guards, so it wraps them: guard rejections and unhandled
# exceptions get the ID too. CORS is added last (see below) and wraps all.

_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

_HTTP_CODES = {
    400: "bad_request",
    401: "unauthorized",
    404: "not_found",
    405: "method_not_allowed",
    413: "file_too_large",
    429: "rate_limited",
}


def _error_response(
    status: int,
    code: str,
    error: str,
    request: Request,
    detail: str | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "")
    body = ErrorResponse(error=error, code=code, detail=detail, request_id=request_id)
    return JSONResponse(status_code=status, content=body.model_dump(), headers=headers)


def _safe_request_id(offered: str | None) -> str:
    """Keep a client's ID if it is short and plain; otherwise make one."""
    if offered and _REQUEST_ID.fullmatch(offered):
        return offered
    return uuid.uuid4().hex


@app.middleware("http")
async def request_id_middleware(request: Request, call_next: Any) -> Response:
    request_id = _safe_request_id(request.headers.get("x-request-id"))
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # Starlette's outermost handler would answer without our header, so
        # an unhandled bug is turned into the error shape here. The
        # traceback goes to the log; the exception text never reaches the client.
        # The exception text can embed document content, so only its type and
        # the stack frames (file, line, function; no source text) are logged.
        _, exc, tb = sys.exc_info()
        frames = "\n".join(f"  {f.filename}:{f.lineno} in {f.name}" for f in traceback.extract_tb(tb))
        logger.error("unhandled %s request_id=%s\n%s", type(exc).__name__, request_id, frames)
        response = _error_response(500, "internal", "Internal error.", request)
    response.headers["X-Request-Id"] = request_id
    duration_ms = int((time.perf_counter() - started) * 1000)
    # The decoded path can carry newlines or escapes; repr() neutralises them.
    logger.info(
        "%s %s %d %d %s",
        request.method,
        _printable(request.url.path),
        response.status_code,
        duration_ms,
        request_id,
    )
    return response


def _printable(text: str) -> str:
    return "".join(ch if ch.isprintable() else f"\\x{ord(ch):02x}" for ch in text)


# The API holds no secrets and no session state, so an open CORS policy is
# safe here and lets the demo UI call it from anywhere. Narrow this if you
# put it behind auth. Added last so it is the outermost layer and its
# headers reach guard rejections and 500s too.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["POST", "GET", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id", "X-Papyrus-Pages"],
)


@app.exception_handler(PapyrusError)
async def papyrus_error_handler(request: Request, exc: PapyrusError) -> JSONResponse:
    # Codes outside the published set (the base class, a missing optional
    # dependency) are reported as internal; the library keeps its own codes.
    code = exc.code if exc.code in ERROR_CODES else "internal"
    return _error_response(exc.http_status, code, str(exc), request)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _HTTP_CODES.get(exc.status_code, "internal" if exc.status_code >= 500 else "bad_request")
    return _error_response(exc.status_code, code, str(exc.detail), request, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    problems = "; ".join(
        f"{'.'.join(str(part) for part in err['loc'][1:]) or 'request'}: {err['msg']}" for err in exc.errors()
    )
    return _error_response(400, "bad_request", "Invalid request.", request, detail=problems)


# ── API docs ─────────────────────────────────────────────────────────
#
# /docs, /redoc and /openapi.json are for developers: on for `papyrus serve`
# and for Papyrus Dev, off for an engine configured with PAPYRUS_API_KEY
# (the private engine behind the site), where they would only advertise it.
# The CDN assets are pinned to exact versions rather than FastAPI's
# floating majors (swagger-ui-dist@5, redoc@2).

SWAGGER_JS = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui-bundle.js"
SWAGGER_CSS = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14/swagger-ui.css"
REDOC_JS = "https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js"


def _docs_public(request: Request) -> bool:
    if os.environ.get("PAPYRUS_HOSTED") == "1" or getattr(request.app.state, "hosted", False):
        return True
    return not os.environ.get("PAPYRUS_API_KEY", "")


def _require_docs(request: Request) -> None:
    if not _docs_public(request):
        raise StarletteHTTPException(404, "Not Found")


@app.get("/openapi.json", include_in_schema=False)
async def openapi_json(request: Request) -> JSONResponse:
    _require_docs(request)
    return JSONResponse(app.openapi())


@app.get("/docs", include_in_schema=False)
async def swagger_ui(request: Request) -> Response:
    from fastapi.openapi.docs import get_swagger_ui_html

    _require_docs(request)
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{app.title} - Swagger UI",
        swagger_js_url=SWAGGER_JS,
        swagger_css_url=SWAGGER_CSS,
    )


@app.get("/redoc", include_in_schema=False)
async def redoc(request: Request) -> Response:
    from fastapi.openapi.docs import get_redoc_html

    _require_docs(request)
    return get_redoc_html(openapi_url="/openapi.json", title=f"{app.title} - ReDoc", redoc_js_url=REDOC_JS)


# ── endpoints ────────────────────────────────────────────────────────


@app.get("/", tags=["meta"])
async def index(request: Request) -> dict[str, Any]:
    """What this service is, for anyone who opens the port in a browser.

    Without this, hitting the root gives a bare 404 and the service looks
    dead when it is running perfectly well.
    """
    return {
        "service": "papyrus",
        "version": __version__,
        "description": "Universal document ingestion — any file in, agent-ready Markdown out.",
        "docs": "/docs" if _docs_public(request) else None,
        "endpoints": {
            "POST /v1/convert": "Convert one document (json | markdown | bundle)",
            "POST /v1/chunk": "Convert and split into embedding-ready chunks",
            "POST /v1/compare": "Convert naively and properly, side by side",
            "POST /v1/detect": "Identify a file without converting it",
            "POST /v1/inspect": "Identify a file and count its pages, without converting it",
            "GET /v1/formats": "Every supported format",
            "GET /health": "Liveness (also /v1/health, and /healthz except on Cloud Run)",
        },
        "formats": len(listing(_registry.supported_formats())["formats"]),
        "example": "curl -F file=@report.pdf http://localhost:8787/v1/convert",
    }


# Cloud Run's front end answers any path ending in "z" itself, so
# /healthz never reaches the app there; /health does.
@app.get("/health", tags=["meta"])
@app.get("/v1/health", tags=["meta"])
@app.get("/healthz", tags=["meta"], include_in_schema=False)
async def healthz() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.get("/v1/formats", response_model=FormatsResponse, tags=["meta"])
async def formats(request: Request) -> FormatsResponse:
    matrix = listing(_registry.supported_formats())
    supported = matrix["formats"]
    max_file_bytes = _limits.max_file_bytes
    if _hosted(request):
        # Papyrus Dev: the plan's file size, not the engine's. The gate only
        # sees POSTs, so there is no plan on this request; the beta has one.
        from papyrus.hosted.plans import PLANS

        max_file_bytes = PLANS["free"].max_file_bytes
    return FormatsResponse(
        count=len(supported),
        formats=supported,
        max_file_bytes=max_file_bytes,
        version=__version__,
        families=matrix["families"],
        statuses=matrix["statuses"],
    )


@app.post("/v1/detect", response_model=DetectResponse, tags=["convert"])
async def detect_endpoint(request: Request, file: Annotated[UploadFile, File()]) -> DetectResponse:
    """Identify a file without converting it."""
    data = await _read(file, _limits_for(request))
    response = _detect_response(data, safe_name(file.filename or "upload"))
    _hosted_note(request, data, response.format)
    return response


@app.post("/v1/inspect", response_model=InspectResponse, tags=["convert"])
async def inspect_endpoint(request: Request, file: Annotated[UploadFile, File()]) -> InspectResponse:
    """Identify a file and count its pages, without converting it.

    `pages` is null when the format has no pages or the file cannot be read;
    inspecting never fails because of what is inside the upload. The
    estimate stops each document where this request's page and slide limits
    would stop a conversion, so it can be lower than `pages`.
    """
    limits = _limits_for(request)
    data = await _read(file, limits)
    filename = safe_name(file.filename or "upload")
    detected = _detect_response(data, filename)
    _hosted_note(request, data, detected.format)
    return InspectResponse(
        **detected.model_dump(),
        pages=await run_in_threadpool(count_pages, data, filename),
        billable_pages_estimate=await run_in_threadpool(estimate_pages, data, filename, limits),
    )


def _detect_response(data: bytes, filename: str) -> DetectResponse:
    detection = detect(filename, data)
    try:
        parser = _registry.get(detection)
        handled_by, supported = parser.label, True
    except UnsupportedFormatError:
        handled_by, supported = None, False
    return DetectResponse(
        filename=filename,
        format=detection.format,
        media_type=detection.media_type,
        extension=detection.extension,
        confidence=detection.confidence,
        detected_via=detection.via,
        size_bytes=len(data),
        supported=supported,
        handled_by=handled_by,
    )


@app.post("/v1/convert", tags=["convert"])
async def convert_endpoint(
    request: Request,
    file: Annotated[UploadFile, File(description="The document to convert.")],
    response_format: Annotated[str, Form(description="json | markdown | bundle")] = "json",
    frontmatter: Annotated[bool, Form()] = True,
    page_anchors: Annotated[bool, Form()] = True,
    images: Annotated[str, Form(description="extract | reference | placeholder | omit")] = "reference",
    tables: Annotated[str, Form(description="pipe | html | csv")] = "pipe",
    chunk: Annotated[bool, Form()] = False,
    chunk_size: Annotated[int, Form(gt=0)] = 1200,
    ocr: Annotated[
        bool,
        Form(description="Papyrus Core only. The hosted service does not run OCR and returns a warning."),
    ] = False,
    include: Annotated[
        str, Form(description="Extras from the same parse, comma-separated: chunks, compare, ir, manifest")
    ] = "",
    spreadsheet_values: Annotated[str, Form(description="displayed (5%) | stored (0.05)")] = "displayed",
) -> Response:
    """Convert one document.

    `response_format=bundle` returns a zip containing the Markdown, the IR,
    any extracted assets and — when requested — `chunks.jsonl`.

    `include=chunks,compare,ir,manifest` adds the retrieval chunks, the
    naive-extraction comparison, the Document IR and the run manifest to the
    JSON response, computed from this one conversion. A client that wants
    several no longer pays for several conversions.
    """
    extras = {part.strip() for part in include.split(",") if part.strip()}
    unknown = extras - {"chunks", "compare", "ir", "manifest"}
    if unknown:
        raise HTTPException(
            400, f"include accepts chunks, compare, ir and manifest, not {', '.join(sorted(unknown))}"
        )
    wants_chunks = chunk or "chunks" in extras
    if spreadsheet_values not in ("displayed", "stored"):
        raise HTTPException(400, "spreadsheet_values must be displayed or stored")
    limits = _limits_for(request)
    options = _options(frontmatter, page_anchors, images, tables, wants_chunks, chunk_size, ocr, limits)
    options.spreadsheet_values = spreadsheet_values  # type: ignore[assignment]
    data = await _read(file, limits)
    filename = safe_name(file.filename or "upload")
    await run_in_threadpool(_hosted_preflight, request, data, filename)
    result = await run_in_threadpool(_converter.convert_bytes, data, filename, options)
    _hosted_check(request, result)

    pages_header = {"X-Papyrus-Pages": str(billable_pages(result))}
    if response_format == "markdown":
        return PlainTextResponse(
            result.markdown, media_type="text/markdown; charset=utf-8", headers=pages_header
        )
    if response_format == "bundle":
        bundle = await run_in_threadpool(_bundle, result, filename)
        bundle.headers.update(pages_header)
        return bundle
    if response_format != "json":
        raise HTTPException(400, "response_format must be json, markdown or bundle")

    payload = ConvertResponse(
        markdown=result.markdown,
        title=result.document.title,
        format=result.detection.format,
        detected_via=result.detection.via,
        filename=filename,
        sha256=result.document.source.sha256,
        word_count=result.document.word_count,
        block_count=len(result.document.blocks),
        assets=[a.to_dict() for a in result.document.assets],
        warnings=result.warnings,
        duration_ms=result.duration_ms,
    )
    body = payload.model_dump()
    if "chunks" in extras:
        body["chunks"] = [c.to_dict() for c in result.chunks]
    if "compare" in extras:
        from papyrus.compare import compare as build_comparison

        comparison = (await run_in_threadpool(build_comparison, data, result)).to_dict()
        body.update(
            baseline=comparison["baseline"],
            recovered=comparison["recovered"],
            headline=comparison["headline"],
        )
    if "ir" in extras:
        body["ir"] = result.document.to_dict()
    if "manifest" in extras:
        body["manifest"] = result.summary()
    return JSONResponse(body, headers=pages_header)


@app.post("/v1/compare", response_model=CompareResponse, tags=["convert"])
async def compare_endpoint(
    request: Request, response: Response, file: Annotated[UploadFile, File()]
) -> CompareResponse:
    """Convert a document twice: naively, and properly.

    Returns both, plus a count of the structure the naive pass could not
    express. This powers the shareable before/after card, and it is the
    only honest way to state the product's claim.
    """
    from papyrus.compare import compare as build_comparison

    limits = _limits_for(request)
    data = await _read(file, limits)
    filename = safe_name(file.filename or "upload")
    await run_in_threadpool(_hosted_preflight, request, data, filename)
    options = ConvertOptions(frontmatter=True, images="placeholder", limits=limits)
    result = await run_in_threadpool(_converter.convert_bytes, data, filename, options)
    _hosted_check(request, result)
    comparison = await run_in_threadpool(build_comparison, data, result)
    if _hosted(request):
        # Billed only on Papyrus Dev; without it /v1/compare sends no such header, as before.
        response.headers["X-Papyrus-Pages"] = str(billable_pages(result))

    return CompareResponse(
        **comparison.to_dict(),
        duration_ms=result.duration_ms,
    )


@app.post("/v1/chunk", response_model=ChunkResponse, tags=["convert"])
async def chunk_endpoint(
    request: Request,
    response: Response,
    file: Annotated[UploadFile, File()],
    chunk_size: Annotated[int, Form(gt=0)] = 1200,
    chunk_overlap: Annotated[int, Form(ge=0)] = 120,
    frontmatter: Annotated[bool, Form()] = False,
) -> ChunkResponse:
    """Convert and split into embedding-ready chunks in one call."""
    limits = _limits_for(request)
    options = ConvertOptions(
        frontmatter=frontmatter,
        chunk=True,
        chunk_size=max(200, min(chunk_size, 8000)),
        chunk_overlap=max(0, min(chunk_overlap, 2000)),
        limits=limits,
    )
    data = await _read(file, limits)
    filename = safe_name(file.filename or "upload")
    await run_in_threadpool(_hosted_preflight, request, data, filename)
    result = await run_in_threadpool(_converter.convert_bytes, data, filename, options)
    _hosted_check(request, result)
    response.headers["X-Papyrus-Pages"] = str(billable_pages(result))

    return ChunkResponse(
        filename=filename,
        format=result.detection.format,
        title=result.document.title,
        chunk_count=len(result.chunks),
        total_tokens=sum(c.token_estimate for c in result.chunks),
        chunks=[c.to_dict() for c in result.chunks],  # type: ignore[arg-type]
        warnings=result.warnings,
        duration_ms=result.duration_ms,
    )


# ── Papyrus Dev hooks ────────────────────────────────────────────────
#
# Each is a no-op unless the hosted gate is installed (PAPYRUS_HOSTED=1).
# Refusals bill 0: the gate bills only 2xx responses.


class _Refused(PapyrusError):
    """A hosted refusal in the one error shape (codes from ERROR_CODES)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.http_status = status
        self.code = code


def _hosted(request: Request) -> bool:
    return bool(getattr(request.app.state, "hosted", False))


def _hosted_plan(request: Request) -> Any:
    plan = getattr(request.state, "plan", None)
    if plan is None:
        from papyrus.hosted.plans import PLANS

        plan = PLANS["free"]
    return plan


def _hosted_note(request: Request, data: bytes, fmt: str | None) -> None:
    """Leave the upload's size and detected format for the usage row (never its name)."""
    if _hosted(request):
        request.state.hosted_usage = (len(data), fmt)


def _hosted_preflight(request: Request, data: bytes, filename: str) -> None:
    """Refuse a document over the plan's pages per document before converting it.

    Uses the cheap count (PDF pages, slides, a ZIP's sum). A document it can't
    count converts under the plan's limits, and `_hosted_check` refuses it
    afterwards if those cut it short.
    """
    if not _hosted(request):
        return
    _hosted_note(request, data, detect(filename, data).format)
    plan = _hosted_plan(request)
    pages = count_pages(data, filename)
    if pages is not None and pages > plan.max_pages_per_document:
        raise _Refused(
            413,
            "too_many_pages",
            f"This document has {pages:,} pages; the {plan.name.capitalize()} plan converts up to "
            f"{plan.max_pages_per_document:,} pages per document. Nothing was billed.",
        )


def _hosted_check(request: Request, result: ConversionResult) -> None:
    """Refuse a conversion that a limit cut short, rather than return part of it."""
    if not _hosted(request):
        return
    if result.truncated:
        plan = _hosted_plan(request)
        raise _Refused(
            413,
            "too_many_pages",
            f"This document has more than {plan.max_pages_per_document:,} pages, the "
            f"{plan.name.capitalize()} plan's limit per document. Nothing was billed.",
        )
    if result.stopped_early:
        seconds = _limits_for(request).max_seconds
        budget = f"the {seconds}-second time budget" if seconds else "its time budget"
        raise _Refused(504, "timeout", f"The conversion ran past {budget}. Nothing was billed.")


# ── helpers ──────────────────────────────────────────────────────────


def _limits_for(request: Request) -> Limits:
    """This request's limits: the hosted plan's when the gate set them, else the engine's."""
    limits = getattr(request.state, "limits", None)
    return limits if isinstance(limits, Limits) else _limits


async def _read(file: UploadFile, limits: Limits | None = None) -> bytes:
    """Read an upload, refusing anything past the size ceiling.

    Read in chunks and stop at the limit so an oversized upload cannot be
    used to exhaust memory before the check runs.
    """
    limit = (limits or _limits).max_file_bytes
    buffer = bytearray()
    while True:
        piece = await file.read(1024 * 1024)
        if not piece:
            break
        buffer.extend(piece)
        if len(buffer) > limit:
            raise HTTPException(413, f"File exceeds the {limit:,}-byte limit.")
    if not buffer:
        raise HTTPException(400, "Empty upload.")
    return bytes(buffer)


def _options(
    frontmatter: bool,
    page_anchors: bool,
    images: str,
    tables: str,
    chunk: bool,
    chunk_size: int,
    ocr: bool,
    limits: Limits | None = None,
) -> ConvertOptions:
    if images not in ("extract", "reference", "placeholder", "omit"):
        raise HTTPException(400, "images must be extract, reference, placeholder or omit")
    if tables not in ("pipe", "html", "csv"):
        raise HTTPException(400, "tables must be pipe, html or csv")
    return ConvertOptions(
        frontmatter=frontmatter,
        page_anchors=page_anchors,
        images=images,  # type: ignore[arg-type]
        table_format=tables,  # type: ignore[arg-type]
        chunk=chunk,
        chunk_size=max(200, min(chunk_size, 8000)),
        ocr=ocr,
        limits=limits or _limits,
    )


def _bundle(result: ConversionResult, filename: str) -> Response:
    stem = bundle_stem(filename)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f"{stem}.md", result.markdown)
        archive.writestr(f"{stem}.json", result.document.to_json())
        if result.chunks:
            archive.writestr(f"{stem}.chunks.jsonl", to_jsonl(result.chunks))
        for asset in result.document.assets:
            if asset.data:
                archive.writestr(f"assets/{safe_name(asset.filename, asset.asset_id)}", asset.data)
        outputs = archive.namelist()
        archive.writestr(
            "manifest.json",
            json.dumps(result.summary(outputs=outputs), indent=2, ensure_ascii=False),
        )
    return Response(
        buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{stem}-papyrus.zip"'},
    )


# ── Papyrus Dev ──────────────────────────────────────────────────────
#
# Only with PAPYRUS_HOSTED=1 exactly: otherwise nothing of papyrus.hosted
# (or any database driver) is imported. The gate goes innermost, so the
# request-ID and CORS middleware above wrap its refusals.

if os.environ.get("PAPYRUS_HOSTED") == "1":
    from papyrus.hosted import install as _install_hosted

    _install_hosted(app, limits=_limits)
