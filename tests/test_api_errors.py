"""One error shape everywhere, and request IDs (spec E6, §6.3).

Every non-2xx response is {"error", "code", "detail", "request_id"}, and
request_id matches the X-Request-Id header, whatever raised it: a guard,
a validation failure, an engine error or a bug.
"""

from __future__ import annotations

import io
import logging
import pathlib
import re
import zipfile

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from papyrus.api import main
from papyrus.api.main import _HTTP_CODES, _safe_request_id, app
from papyrus.api.schemas import ERROR_CODES
from papyrus.errors import MissingDependencyError, PapyrusError

KEYS = {"error", "code", "detail", "request_id"}


@pytest.fixture()
def client() -> TestClient:
    main._rate_window.clear()
    yield TestClient(app)
    main._rate_window.clear()


def _shape(response, status: int, code: str) -> dict:
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == KEYS, body
    assert body["code"] == code
    assert isinstance(body["error"], str) and body["error"]
    assert body["request_id"] == response.headers["x-request-id"]
    return body


def _txt(content: bytes = b"hi") -> dict:
    return {"file": ("a.txt", content, "text/plain")}


def test_unknown_include_is_bad_request(client):
    _shape(client.post("/v1/convert", files=_txt(), data={"include": "bogus"}), 400, "bad_request")


def test_missing_file_field_is_bad_request_not_422(client):
    body = _shape(client.post("/v1/convert", data={"response_format": "json"}), 400, "bad_request")
    assert "file" in body["detail"]


def test_wrong_type_form_field_is_bad_request(client):
    body = _shape(client.post("/v1/convert", files=_txt(), data={"chunk_size": "many"}), 400, "bad_request")
    assert "chunk_size" in body["detail"]


def test_unsupported_format(client):
    ole2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(512)
    r = client.post("/v1/convert", files={"file": ("old.doc", ole2, "application/msword")})
    _shape(r, 415, "unsupported_format")


def test_corrupt_pdf_is_parse_error(client):
    r = client.post("/v1/convert", files={"file": ("bad.pdf", b"%PDF-1.7 garbage", "application/pdf")})
    _shape(r, 422, "parse_error")


def test_oversized_file(client, monkeypatch):
    monkeypatch.setattr(main._limits, "max_file_bytes", 10)
    _shape(client.post("/v1/convert", files=_txt(b"x" * 100)), 413, "file_too_large")


def test_zip_bomb_is_limit_exceeded(client):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("bomb.txt", b"0" * (5 * 1024 * 1024))
    files = {"file": ("bomb.zip", buffer.getvalue(), "application/zip")}
    _shape(client.post("/v1/convert", files=files), 422, "limit_exceeded")


def test_missing_key_is_unauthorized(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_API_KEY", "s3cret")
    _shape(client.post("/v1/detect", files=_txt()), 401, "unauthorized")


def test_rate_limit(client, monkeypatch):
    monkeypatch.delenv("PAPYRUS_API_KEY", raising=False)
    monkeypatch.setenv("PAPYRUS_RATE_LIMIT_PER_MINUTE", "1")
    assert client.post("/v1/detect", files=_txt()).status_code == 200
    r = client.post("/v1/detect", files=_txt())
    _shape(r, 429, "rate_limited")
    assert int(r.headers["retry-after"]) >= 1


def test_unknown_route_has_the_error_shape(client):
    _shape(client.get("/v1/nothing-here"), 404, "bad_request")


def test_a_bug_is_internal_and_never_leaks_its_message(client, monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise RuntimeError("secret")

    monkeypatch.setattr(main._converter, "convert_bytes", boom)
    with caplog.at_level(logging.ERROR, logger="papyrus.api"):
        r = client.post("/v1/convert", files=_txt())
    body = _shape(r, 500, "internal")
    assert "secret" not in r.text
    assert body["detail"] is None
    # The traceback is logged for the operator, tagged with the request ID.
    assert any(body["request_id"] in rec.getMessage() for rec in caplog.records)


def test_success_responses_carry_a_request_id_too(client):
    r = client.post("/v1/detect", files=_txt())
    assert r.status_code == 200 and len(r.headers["x-request-id"]) == 32
    assert client.get("/health").headers["x-request-id"]


def test_unsafe_request_id_is_replaced(client):
    r = client.post("/v1/detect", files={"file": ("a.txt", b"hi")}, headers={"X-Request-Id": "x" * 200})
    assert r.headers["x-request-id"] != "x" * 200 and len(r.headers["x-request-id"]) == 32


@pytest.mark.parametrize(
    "bad", ["has space", "new\tline", "semi;colon", "", "é" * 3, "a" * 65, "abc\n", "abc\r\n"]
)
def test_request_ids_outside_the_safe_alphabet_are_replaced(client, bad):
    r = client.post("/v1/detect", files=_txt(), headers={"X-Request-Id": bad.encode("utf-8")})
    assert r.headers["x-request-id"] != bad and len(r.headers["x-request-id"]) == 32


def test_client_request_id_is_echoed(client):
    r = client.post("/v1/detect", files={"file": ("a.txt", b"hi")}, headers={"X-Request-Id": "abc-123"})
    assert r.headers["x-request-id"] == "abc-123"


def test_client_request_id_is_echoed_in_error_bodies(client):
    r = client.post(
        "/v1/convert", files=_txt(), data={"include": "bogus"}, headers={"X-Request-Id": "req.42_A"}
    )
    assert _shape(r, 400, "bad_request")["request_id"] == "req.42_A"


def test_each_request_is_logged_once_without_the_file_name(client, caplog):
    with caplog.at_level(logging.INFO, logger="papyrus.api"):
        client.post(
            "/v1/detect",
            files={"file": ("private-salary-review.txt", b"hi")},
            headers={"X-Request-Id": "log-check-1"},
        )
    lines = [rec.getMessage() for rec in caplog.records if "log-check-1" in rec.getMessage()]
    assert len(lines) == 1
    assert lines[0].startswith("POST /v1/detect 200 ")
    assert "private-salary-review" not in " ".join(rec.getMessage() for rec in caplog.records)


@pytest.mark.parametrize("bad", ["abc\n", "abc\r\n", "a b", "", None, "x" * 65])
def test_safe_request_id_rejects_unsafe_values(bad):
    assert len(_safe_request_id(bad)) == 32


def test_safe_request_id_keeps_plain_values():
    assert _safe_request_id("abc-1.2_X") == "abc-1.2_X"


def test_library_codes_outside_the_published_set_become_internal(client, monkeypatch):
    def missing(*args, **kwargs):
        raise MissingDependencyError("OCR needs the ocr extra.")

    monkeypatch.setattr(main._converter, "convert_bytes", missing)
    body = _shape(client.post("/v1/convert", files=_txt()), 501, "internal")
    assert body["error"] == "OCR needs the ocr extra."


def _subclasses(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from _subclasses(sub)


def test_the_api_only_emits_published_codes():
    emitted = set(_HTTP_CODES.values()) | {"bad_request", "internal"}
    emitted |= {
        c.code if c.code in ERROR_CODES else "internal" for c in (PapyrusError, *_subclasses(PapyrusError))
    }
    assert emitted <= ERROR_CODES


def test_errors_doc_lists_exactly_the_published_codes():
    doc = pathlib.Path(__file__).resolve().parents[1] / "docs" / "errors.md"
    listed = re.findall(r"^\| `([a-z_]+)` \|", doc.read_text(), flags=re.M)
    assert len(listed) == len(set(listed)) and set(listed) == ERROR_CODES
