"""Regenerate web/lib/__golden__/sample-docx.json from the real engine.

The site builds the agent package in the browser (web/lib/package.ts) and it
must match what the engine's own `response_format=bundle` returns. This runs
the engine in-process twice on one small fixture with the site's options:
once as the site's JSON request, once as a bundle. The test in
web/lib/package.test.ts compares the site's package with the bundle.

    PYTHONPATH=src python scripts/make_package_golden.py
"""

from __future__ import annotations

import io
import json
import pathlib
import zipfile

from fastapi.testclient import TestClient

from papyrus.api.main import app

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "sample.docx"
OUT = ROOT / "web" / "lib" / "__golden__" / "sample-docx.json"

# The site's options (web/lib/server/convert-proxy.ts engineForm).
SITE_OPTIONS = {"chunk": "true", "chunk_size": "1200", "images": "placeholder", "frontmatter": "true"}


def main() -> None:
    client = TestClient(app)
    data = FIXTURE.read_bytes()

    def post(extra: dict[str, str]):
        response = client.post(
            "/v1/convert",
            files={"file": (FIXTURE.name, data)},
            data={**SITE_OPTIONS, **extra},
        )
        response.raise_for_status()
        return response

    body = post({"include": "chunks,compare,ir,manifest"}).json()
    archive = zipfile.ZipFile(io.BytesIO(post({"response_format": "bundle"}).content))
    bundle: dict[str, object] = {}
    for name in archive.namelist():
        text = archive.read(name).decode("utf-8")
        if name.endswith(".json"):
            bundle[name] = json.loads(text)
        elif name.endswith(".jsonl"):
            bundle[name] = [json.loads(line) for line in text.splitlines() if line]
        else:
            bundle[name] = text
    OUT.write_text(json.dumps({"json": body, "bundle": bundle}, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size} bytes): {', '.join(bundle)}")


if __name__ == "__main__":
    main()
