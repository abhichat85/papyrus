"""scripts/launch_check.sh against a stub site: good, and broken one check at a time."""

from __future__ import annotations

import os
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "launch_check.sh"
SAMPLES = re.findall(
    r'^\s*\w+\.save\(OUT / "([^"]+)"\)',
    (ROOT / "scripts" / "make_samples.py").read_text(encoding="utf-8"),
    re.M,
)
KEY = "pap_live_TESTKEYSECRET1234567890abcdefghijklmnopqrs"
PAGES = ["/", "/formats", "/convert/pdf", "/privacy"]
GOOD = {
    "sitemap_status": 200,
    "page_missing": None,  # a sitemap path that 404s
    "sample_missing": None,
    "pages_header": "40",
    "link_type": "text/markdown; charset=utf-8",
    "og_type": "image/png",
    "drop_header": None,
    "dashboard_status": 307,
    "api_status": 200,
}


def _handler(config: dict):
    class Stub(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, status, body=b"", headers=None):
            self.send_response(status)
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _site_headers(self):
            headers = {
                "Referrer-Policy": "strict-origin",
                "X-Content-Type-Options": "nosniff",
                "Strict-Transport-Security": "max-age=63072000",
                "Content-Type": "text/html",
            }
            headers.pop(config["drop_header"], None)
            return headers

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/sitemap.xml":
                if config["sitemap_status"] != 200:
                    return self._send(config["sitemap_status"])
                locs = "".join(f"<url><loc>https://elsewhere.example{p}</loc></url>" for p in PAGES)
                return self._send(
                    200, f"<urlset>{locs}</urlset>".encode(), {"Content-Type": "application/xml"}
                )
            if path == config["page_missing"]:
                return self._send(404)
            if path.startswith("/samples/"):
                if path.endswith(config["sample_missing"] or "\0"):
                    return self._send(404)
                return self._send(200, b"x")
            if path == "/dashboard":
                headers = (
                    {"Location": "/signin"} if config["dashboard_status"] in (301, 302, 307, 308) else {}
                )
                return self._send(config["dashboard_status"], b"", headers)
            if path == "/og.png":
                return self._send(200, b"\x89PNG", {"Content-Type": config["og_type"]})
            if path.startswith("/https:") or path.startswith("/http:"):
                if "format=md" not in self.path:
                    return self._send(200, b"<html>", self._site_headers())
                return self._send(200, b"# Title\n\nText\n", {"Content-Type": config["link_type"]})
            if path in PAGES:
                body = b'<html><head><meta property="og:image" content="https://elsewhere.example/og.png"/></head></html>'
                return self._send(200, body, self._site_headers())
            return self._send(404)

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            if self.path == "/api/convert":
                return self._send(200, b"{}", {"X-Papyrus-Pages": config["pages_header"]})
            if self.path == "/v1/convert":
                if self.headers.get("Authorization") != f"Bearer {KEY}":
                    return self._send(401, b"{}")
                return self._send(config["api_status"], b"{}", {"X-Papyrus-Pages": "50"})
            return self._send(404)

    return Stub


@pytest.fixture
def stub():
    config = dict(GOOD)
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler(config))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield config, f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    thread.join()


def _run(url: str, **env) -> subprocess.CompletedProcess:
    environment = {k: v for k, v in os.environ.items() if not k.startswith("PAPYRUS_")}
    environment.update(SITE_URL=url, **env)
    return subprocess.run(
        ["bash", str(SCRIPT)], env=environment, capture_output=True, text=True, timeout=300, cwd=ROOT
    )


def test_script_is_executable_and_parses():
    assert os.access(SCRIPT, os.X_OK)
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0
    text = SCRIPT.read_text(encoding="utf-8")
    assert "papyrus-web.vercel.app" in text and "${SITE_URL:-" in text


def test_good_stub_passes(stub):
    _, url = stub
    result = _run(url)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Launch check passed" in result.stdout
    assert "skip Free API" in result.stdout


@pytest.mark.parametrize(
    ("change", "expect"),
    [
        ({"sitemap_status": 500}, "sitemap.xml"),
        ({"page_missing": "/privacy"}, "sitemap /privacy"),
        ({"sample_missing": SAMPLES[0]}, f"sample {SAMPLES[0]}"),
        ({"pages_header": "39"}, "X-Papyrus-Pages"),
        ({"link_type": "text/html"}, "text/markdown"),
        ({"og_type": "text/html"}, "image/png"),
        ({"drop_header": "Referrer-Policy"}, "Referrer-Policy is missing"),
        ({"drop_header": "X-Content-Type-Options"}, "X-Content-Type-Options is missing"),
        ({"drop_header": "Strict-Transport-Security"}, "Strict-Transport-Security is missing"),
        ({"dashboard_status": 200}, "/dashboard"),
    ],
)
def test_each_broken_check_fails(stub, change, expect):
    config, url = stub
    config.update(change)
    result = _run(url)
    assert result.returncode == 1, result.stdout
    failures = [line for line in result.stdout.splitlines() if line.startswith("FAIL")]
    assert any(expect in line for line in failures), result.stdout


def test_api_branch_passes_and_never_prints_the_key(stub):
    _, url = stub
    result = _run(url, PAPYRUS_API_URL=url, PAPYRUS_TEST_KEY=KEY)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Free API: 50-page PDF converts" in result.stdout
    assert KEY not in result.stdout + result.stderr
    assert "TESTKEYSECRET" not in result.stdout + result.stderr


def test_api_branch_failure_fails_and_never_prints_the_key(stub):
    config, url = stub
    config["api_status"] = 504
    result = _run(url, PAPYRUS_API_URL=url, PAPYRUS_TEST_KEY=KEY)
    assert result.returncode == 1
    assert "Free API" in result.stdout
    assert "TESTKEYSECRET" not in result.stdout + result.stderr


def test_wrong_key_is_a_failure_without_printing_it(stub):
    _, url = stub
    result = _run(url, PAPYRUS_API_URL=url, PAPYRUS_TEST_KEY=KEY + "x")
    assert result.returncode == 1
    assert "TESTKEYSECRET" not in result.stdout + result.stderr


def test_script_never_puts_the_key_on_a_command_line():
    text = SCRIPT.read_text(encoding="utf-8")
    assert "set -x" not in text and "xtrace" not in text
    for line in text.splitlines():
        if "$PAPYRUS_TEST_KEY" in line and not line.lstrip().startswith("#"):
            assert "curl" not in line and "echo" not in line
