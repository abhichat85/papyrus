"""HTTP surface.

The API is thin by design — these check the contract and the guards, not
the conversion logic, which `test_parsers.py` already covers.
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from papyrus.api.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def _upload(fixtures, name: str) -> dict:
    return {"file": (name, (fixtures / name).read_bytes(), "application/octet-stream")}


# ── meta ─────────────────────────────────────────────────────────────


def test_root_describes_the_service(client):
    """Opening the port in a browser must not look like a dead server."""
    body = client.get("/").json()
    assert body["service"] == "papyrus"
    assert body["docs"] == "/docs"
    assert "POST /v1/convert" in body["endpoints"]
    assert body["formats"] > 15


def test_healthz(client):
    assert client.get("/healthz").json()["status"] == "ok"


def test_health_alias_for_cloud_run(client):
    # Cloud Run swallows paths ending in "z", so /health is the one that works there.
    assert client.get("/health").json()["status"] == "ok"


def test_formats_lists_every_parser(client):
    body = client.get("/v1/formats").json()
    assert body["count"] > 15 and body["count"] == len(body["formats"])
    assert "pdf" in body["formats"] and "docx" in body["formats"]
    assert body["max_file_bytes"] > 0
    # Formats Papyrus refuses, and the registry's catch-alls, are not "supported".
    assert not {"binary", "unknown", "ole2", "audio", "video"} & set(body["formats"])


def test_formats_presents_the_1_0_matrix(client):
    from papyrus.formats import support_matrix

    body = client.get("/v1/formats").json()
    families = body["families"]
    assert [f["family"] for f in families] == [e["family"] for e in support_matrix()]
    pdf = families[0]
    assert pdf["status"] == "supported" and pdf["status_label"] == "Supported"
    assert pdf["extensions"] == [".pdf"] and pdf["formats"] == ["pdf"]
    assert "fixtures" not in pdf
    av = next(f for f in families if f["family"] == "Audio and video")
    assert av["status"] == "not_supported" and ".mp3" in av["extensions"]
    assert set(body["statuses"]) == {"supported", "local_only", "detected_only", "not_supported"}


def test_docs_are_served_without_an_engine_key(client, monkeypatch):
    monkeypatch.delenv("PAPYRUS_API_KEY", raising=False)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 200, path
    assert client.get("/").json()["docs"] == "/docs"


def test_docs_pin_their_cdn_assets(client, monkeypatch):
    import re as _re

    monkeypatch.delenv("PAPYRUS_API_KEY", raising=False)
    for path in ("/docs", "/redoc"):
        html = client.get(path).text
        urls = _re.findall(r"https://cdn\.jsdelivr\.net/npm/[^\"']+", html)
        assert urls, path
        for url in urls:
            # An exact version (name@x.y.z), never a floating major like @5.
            assert _re.search(r"@\d+\.\d+\.\d+/", url), url


def test_docs_are_hidden_on_a_keyed_engine(client, monkeypatch):
    """The private engine behind the site does not publish its schema."""
    monkeypatch.setenv("PAPYRUS_API_KEY", "s3cret")
    monkeypatch.delenv("PAPYRUS_HOSTED", raising=False)
    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        r = client.get(path)
        assert r.status_code == 404, path
        assert r.json()["code"] == "not_found"
    assert client.get("/").json()["docs"] is None


def test_docs_stay_on_for_papyrus_dev(client, monkeypatch):
    monkeypatch.setenv("PAPYRUS_API_KEY", "s3cret")
    monkeypatch.setenv("PAPYRUS_HOSTED", "1")
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_openapi_schema_is_served(client):
    assert client.get("/openapi.json").status_code == 200


# ── detect ───────────────────────────────────────────────────────────


def test_detect_identifies_without_converting(client, fixtures):
    body = client.post("/v1/detect", files=_upload(fixtures, "sample.pdf")).json()
    assert body["format"] == "pdf"
    assert body["detected_via"] == "magic"
    assert body["supported"] is True


def test_detect_sees_through_a_lying_extension(client, fixtures):
    data = (fixtures / "sample.pdf").read_bytes()
    body = client.post("/v1/detect", files={"file": ("invoice.docx", data, "x")}).json()
    assert body["format"] == "pdf"


# ── convert ──────────────────────────────────────────────────────────


@pytest.mark.parametrize("name", ["sample.pdf", "sample.docx", "sample.pptx", "sample.xlsx", "sample.csv"])
def test_convert_returns_markdown_and_provenance(client, fixtures, name):
    response = client.post("/v1/convert", files=_upload(fixtures, name))
    assert response.status_code == 200
    body = response.json()
    assert body["markdown"].strip()
    assert len(body["sha256"]) == 64
    assert body["word_count"] > 0
    assert body["duration_ms"] >= 0


def test_convert_can_return_raw_markdown(client, fixtures):
    response = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.docx"), data={"response_format": "markdown"}
    )
    assert response.headers["content-type"].startswith("text/markdown")
    assert response.text.startswith("---\n")


def test_convert_bundle_is_a_zip_with_everything(client, fixtures):
    response = client.post(
        "/v1/convert",
        files=_upload(fixtures, "sample.pptx"),
        data={"response_format": "bundle", "chunk": "true"},
    )
    assert response.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert "sample.md" in names
        assert "sample.json" in names
        assert "sample.chunks.jsonl" in names
        assert "manifest.json" in names
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "pptx"
        # The IR in the bundle must be parseable, not just present.
        ir = json.loads(archive.read("sample.json"))
        assert ir["blocks"]


def test_bundle_manifest_lists_its_outputs(client, fixtures):
    response = client.post(
        "/v1/convert",
        files=_upload(fixtures, "sample.pptx"),
        data={"response_format": "bundle", "chunk": "true"},
    )
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert sorted(manifest["outputs"]) == sorted(n for n in archive.namelist() if n != "manifest.json")
        assert manifest["schema_version"] == "1.0"
        assert manifest["options"]["chunk"] is True


def test_convert_honours_rendering_options(client, fixtures):
    response = client.post(
        "/v1/convert",
        files=_upload(fixtures, "sample.pdf"),
        data={"frontmatter": "false", "page_anchors": "false"},
    )
    markdown = response.json()["markdown"]
    assert not markdown.startswith("---\n")
    assert "papyrus:page" not in markdown


def test_convert_rejects_an_unknown_response_format(client, fixtures):
    response = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.csv"), data={"response_format": "xml"}
    )
    assert response.status_code == 400


def test_convert_rejects_an_invalid_image_mode(client, fixtures):
    response = client.post("/v1/convert", files=_upload(fixtures, "sample.csv"), data={"images": "sideways"})
    assert response.status_code == 400


# ── compare ──────────────────────────────────────────────────────────


def test_compare_returns_both_sides_and_the_delta(client, fixtures):
    response = client.post("/v1/compare", files=_upload(fixtures, "sample.docx"))
    assert response.status_code == 200
    body = response.json()
    assert "Metric" not in body["baseline"], "the naive Word path must not find tables"
    assert "| Metric | 2024 | 2025 |" in body["markdown"]
    assert body["recovered"]["tables"] == 1
    assert body["headline"].startswith("Recovered ")


def test_pages_header_without_hosting_is_as_before_stage_3b(client, fixtures):
    # /v1/convert and /v1/chunk always sent it; /v1/compare sends it only on Papyrus Dev.
    for path in ("/v1/convert", "/v1/chunk"):
        assert client.post(path, files=_upload(fixtures, "sample.docx")).headers["x-papyrus-pages"].isdigit()
    assert "x-papyrus-pages" not in client.post("/v1/compare", files=_upload(fixtures, "sample.docx")).headers


def test_compare_works_for_every_demo_sample(client, fixtures):
    for name in ("sample.pdf", "sample.pptx", "sample.xlsx", "sample.csv"):
        body = client.post("/v1/compare", files=_upload(fixtures, name)).json()
        assert body["markdown"]
        assert body["headline"]


def test_root_advertises_compare(client):
    assert "POST /v1/compare" in client.get("/").json()["endpoints"]


# ── chunk ────────────────────────────────────────────────────────────


def test_chunk_returns_embedding_ready_records(client, fixtures):
    response = client.post("/v1/chunk", files=_upload(fixtures, "sample.pdf"), data={"chunk_size": "300"})
    body = response.json()
    assert body["chunk_count"] >= 1
    assert body["total_tokens"] > 0
    first = body["chunks"][0]
    assert set(first) >= {"id", "text", "heading_path", "pages", "token_estimate"}


def test_convert_can_include_chunks_and_comparison_from_one_parse(client, fixtures, monkeypatch):
    # The demo used to call /v1/convert, /v1/chunk and /v1/compare for every
    # drop: three full conversions of the same bytes. `include` returns the
    # extras from the one parse, so the hosted engine does a third of the work.
    from papyrus.api import main

    calls = []
    original = main._converter.convert_bytes
    monkeypatch.setattr(
        main._converter, "convert_bytes", lambda *a, **k: calls.append(1) or original(*a, **k)
    )

    response = client.post(
        "/v1/convert",
        files=_upload(fixtures, "sample.docx"),
        data={"include": "chunks,compare", "chunk_size": "300"},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(calls) == 1, "one request, one conversion"
    assert body["markdown"]
    assert body["chunks"] and set(body["chunks"][0]) >= {"id", "text", "heading_path", "token_estimate"}
    assert "Metric" not in body["baseline"]
    assert body["recovered"]["tables"] == 1
    assert body["headline"].startswith("Recovered ")


def test_convert_without_include_keeps_its_original_shape(client, fixtures):
    body = client.post("/v1/convert", files=_upload(fixtures, "sample.docx")).json()
    assert "chunks" not in body and "baseline" not in body and "recovered" not in body


def test_convert_rejects_an_unknown_include(client, fixtures):
    response = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.docx"), data={"include": "everything"}
    )
    assert response.status_code == 400


def test_convert_rejects_a_bogus_include_alongside_a_valid_one(client, fixtures):
    response = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.docx"), data={"include": "ir,bogus"}
    )
    assert response.status_code == 400
    body = response.json()
    assert set(body) == {"error", "code", "detail", "request_id"}
    assert body["code"] == "bad_request"


# ── deployment guards: shared key and per-visitor rate limit ─────────


@pytest.fixture()
def guarded(monkeypatch):
    from papyrus.api import main

    monkeypatch.setenv("PAPYRUS_API_KEY", "s3cret")
    main._rate_window.clear()
    yield main
    main._rate_window.clear()


def test_with_a_key_configured_posts_need_it(client, fixtures, guarded):
    upload = _upload(fixtures, "sample.docx")
    assert client.post("/v1/detect", files=upload).status_code == 401
    wrong = client.post("/v1/detect", files=upload, headers={"x-papyrus-key": "nope"})
    assert wrong.status_code == 401
    assert wrong.json()["code"] == "unauthorized"
    right = client.post("/v1/detect", files=upload, headers={"x-papyrus-key": "s3cret"})
    assert right.status_code == 200


def test_with_a_key_configured_meta_endpoints_stay_open(client, guarded):
    assert client.get("/healthz").status_code == 200
    assert client.get("/v1/formats").status_code == 200
    assert client.get("/").status_code == 200


def test_without_a_key_configured_nothing_changes(client, fixtures, monkeypatch):
    monkeypatch.delenv("PAPYRUS_API_KEY", raising=False)
    assert client.post("/v1/detect", files=_upload(fixtures, "sample.docx")).status_code == 200


def test_rate_limit_counts_each_visitor_separately(client, fixtures, guarded, monkeypatch):
    monkeypatch.setenv("PAPYRUS_RATE_LIMIT_PER_MINUTE", "2")
    upload = _upload(fixtures, "sample.docx")
    alice = {"x-papyrus-key": "s3cret", "x-papyrus-client": "203.0.113.7"}
    bob = {"x-papyrus-key": "s3cret", "x-papyrus-client": "198.51.100.9"}
    assert client.post("/v1/detect", files=upload, headers=alice).status_code == 200
    assert client.post("/v1/detect", files=upload, headers=alice).status_code == 200
    limited = client.post("/v1/detect", files=upload, headers=alice)
    assert limited.status_code == 429
    assert limited.json()["code"] == "rate_limited"
    assert int(limited.headers["retry-after"]) >= 1
    assert client.post("/v1/detect", files=upload, headers=bob).status_code == 200


def test_client_header_is_only_trusted_with_the_key(client, fixtures, monkeypatch):
    # Without a key anyone could claim a fresh identity per request, so the
    # header is ignored and the connection's own address is what counts.
    from papyrus.api import main

    monkeypatch.delenv("PAPYRUS_API_KEY", raising=False)
    monkeypatch.setenv("PAPYRUS_RATE_LIMIT_PER_MINUTE", "1")
    main._rate_window.clear()
    upload = _upload(fixtures, "sample.docx")
    assert client.post("/v1/detect", files=upload, headers={"x-papyrus-client": "1.1.1.1"}).status_code == 200
    second = client.post("/v1/detect", files=upload, headers={"x-papyrus-client": "2.2.2.2"})
    assert second.status_code == 429
    main._rate_window.clear()


# ── errors and guards ────────────────────────────────────────────────


def test_empty_upload_is_a_400(client):
    response = client.post("/v1/convert", files={"file": ("empty.txt", b"", "text/plain")})
    assert response.status_code == 400


def test_unsupported_format_is_a_415(client):
    ole2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 512
    response = client.post("/v1/convert", files={"file": ("old.doc", ole2, "application/msword")})
    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_format"


def test_audio_is_a_415_not_mojibake(client):
    mp3 = b"ID3\x04\x00\x00\x00\x00\x00\x00" + bytes(512)
    response = client.post("/v1/convert", files={"file": ("song.mp3", mp3, "audio/mpeg")})
    assert response.status_code == 415
    assert response.json()["code"] == "unsupported_format"
    assert "Audio and video" in response.json()["error"]


def test_corrupt_document_is_a_422_not_a_500(client, fixtures):
    data = (fixtures / "sample.docx").read_bytes()[:400]
    response = client.post("/v1/convert", files={"file": ("broken.docx", data, "x")})
    assert response.status_code == 422
    assert response.json()["code"] == "parse_error"


def test_oversized_upload_is_a_413(client, monkeypatch):
    from papyrus.api import main

    monkeypatch.setattr(main._limits, "max_file_bytes", 1024)
    response = client.post("/v1/convert", files={"file": ("big.txt", b"x" * 4096, "text/plain")})
    assert response.status_code == 413


def test_upload_filename_cannot_escape_with_path_traversal(client):
    response = client.post(
        "/v1/convert", files={"file": ("../../etc/passwd.txt", b"root:x:0:0", "text/plain")}
    )
    assert response.status_code == 200
    assert "/" not in response.json()["filename"]
    assert ".." not in response.json()["filename"]


# ── /v1 names, inspect, ir/manifest includes, page header ────────────


def _hard(fixtures, name: str) -> dict:
    return {"file": (name, (fixtures / "hard" / name).read_bytes(), "application/octet-stream")}


def test_v1_health_matches_health(client):
    response = client.get("/v1/health")
    assert response.status_code == 200
    assert response.json() == client.get("/health").json()


def test_inspect_counts_pages_of_a_pdf(client, fixtures):
    response = client.post("/v1/inspect", files=_hard(fixtures, "financial-12p.pdf"))
    assert response.status_code == 200
    body = response.json()
    assert body["format"] == "pdf"
    assert body["pages"] == 12
    assert body["billable_pages_estimate"] == 12


def test_inspect_estimate_matches_what_a_conversion_would_count(client, fixtures, monkeypatch):
    # A page limit stops the conversion; the estimate must stop there too,
    # while `pages` stays the file's own count.
    from papyrus.api import main

    monkeypatch.setattr(main._limits, "max_pdf_pages", 5)
    body = client.post("/v1/inspect", files=_hard(fixtures, "financial-12p.pdf")).json()
    assert body["pages"] == 12
    converted = client.post("/v1/convert", files=_hard(fixtures, "financial-12p.pdf"))
    assert converted.status_code == 200, converted.text
    assert converted.headers["x-papyrus-pages"] == "5"
    assert body["billable_pages_estimate"] == 5


def test_inspect_has_no_page_count_for_unpaged_formats(client, fixtures):
    body = client.post("/v1/inspect", files=_upload(fixtures, "sample.docx")).json()
    assert body["pages"] is None
    assert body["billable_pages_estimate"] is None


def test_inspect_answers_for_a_corrupt_pdf(client):
    files = {"file": ("broken.pdf", b"%PDF-1.7\nnot really a pdf", "application/pdf")}
    response = client.post("/v1/inspect", files=files)
    assert response.status_code == 200
    assert response.json()["pages"] is None


def test_inspect_is_guarded_like_detect(client, fixtures, monkeypatch):
    monkeypatch.setenv("PAPYRUS_API_KEY", "secret")
    assert client.post("/v1/inspect", files=_upload(fixtures, "sample.docx")).status_code == 401


def test_convert_can_include_ir_and_manifest(client, fixtures):
    response = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.docx"), data={"include": "ir,manifest"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ir"]["schema_version"] == "1.0"
    assert body["manifest"]["sha256"] == body["sha256"]


def test_ir_and_manifest_leave_markdown_responses_alone(client, fixtures):
    plain = client.post(
        "/v1/convert", files=_upload(fixtures, "sample.docx"), data={"response_format": "markdown"}
    )
    extra = client.post(
        "/v1/convert",
        files=_upload(fixtures, "sample.docx"),
        data={"response_format": "markdown", "include": "ir,manifest"},
    )
    assert extra.status_code == 200

    # The Markdown carries no timestamp, so the two responses are identical.
    assert "converted_at" not in plain.text
    assert extra.text == plain.text


def test_bundles_of_the_same_bytes_are_identical_apart_from_the_manifest(client, fixtures):
    def entries() -> dict[str, bytes]:
        r = client.post(
            "/v1/convert",
            files=_upload(fixtures, "sample.docx"),
            data={"response_format": "bundle", "chunk": "true"},
        )
        assert r.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            return {name: z.read(name) for name in z.namelist()}

    first, second = entries(), entries()
    assert first.keys() == second.keys()
    # manifest.json records when and how long; everything else is the conversion.
    for name in first.keys() - {"manifest.json"}:
        assert first[name] == second[name], name
    assert "converted_at" in json.loads(first["manifest.json"])


def test_pages_header_on_convert_and_chunk(client, fixtures):
    for path, data in (
        ("/v1/convert", {}),
        ("/v1/convert", {"response_format": "markdown"}),
        ("/v1/convert", {"response_format": "bundle"}),
        ("/v1/chunk", {}),
    ):
        response = client.post(path, files=_hard(fixtures, "financial-12p.pdf"), data=data)
        assert response.status_code == 200, (path, data)
        assert response.headers["X-Papyrus-Pages"] == "12", (path, data)


# ── the event loop stays free ────────────────────────────────────────


def _slow_converter(monkeypatch, started, release):
    """Replace the converter with one that blocks until `release` (at most 5 s)."""
    from papyrus.api import main

    original = main._converter.convert_bytes

    def slow(*args, **kwargs):
        started.set()
        release.wait(5)
        return original(*args, **kwargs)

    monkeypatch.setattr(main._converter, "convert_bytes", slow)


@pytest.mark.parametrize("path", ["/v1/convert", "/v1/chunk", "/v1/compare"])
def test_a_slow_conversion_does_not_block_health(monkeypatch, path):
    """Conversion is CPU-bound; on the event loop it would stall every request.

    The converter blocks until health has answered (or 5 s pass), so a
    conversion run on the loop fails this test in about 5 s instead of hanging.
    """
    import threading
    import time

    started, release = threading.Event(), threading.Event()
    _slow_converter(monkeypatch, started, release)
    # One shared portal (one event loop) for both requests, as under uvicorn.
    with TestClient(app) as shared:
        results: dict[str, int] = {}
        worker = threading.Thread(
            target=lambda: results.update(
                status=shared.post(path, files={"file": ("a.txt", b"hello", "text/plain")}).status_code
            )
        )
        worker.start()
        try:
            assert started.wait(5), "the conversion never started"
            began = time.perf_counter()
            health = shared.get("/v1/health")
            elapsed = time.perf_counter() - began
        finally:
            release.set()
            worker.join(10)
    assert health.status_code == 200
    assert elapsed < 2, f"/v1/health waited {elapsed:.1f}s behind a conversion"
    assert results["status"] == 200


def test_errors_raised_off_the_loop_keep_their_shape(client):
    """A parse error raised in the worker thread is still a 422 with a request ID."""
    response = client.post(
        "/v1/convert", files={"file": ("b.docx", b"PK\x03\x04broken", "x")}, headers={"x-request-id": "abc"}
    )
    assert response.status_code == 422
    body = response.json()
    assert body["request_id"] == "abc" and body["code"] == "parse_error"
