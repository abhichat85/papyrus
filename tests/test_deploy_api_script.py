"""Static checks on the papyrus-api deploy files (nothing is deployed or built)."""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "deploy" / "cloudrun-api.sh"
CHECKLIST = ROOT / "deploy" / "DEV-BETA.md"
DOCKERFILE = ROOT / "Dockerfile"


def _text() -> str:
    return SCRIPT.read_text(encoding="utf-8")


def test_script_exists_and_is_executable():
    assert SCRIPT.is_file()
    assert os.access(SCRIPT, os.X_OK)


def test_script_is_valid_bash():
    subprocess.run(["bash", "-n", str(SCRIPT)], check=True)


def test_script_has_the_service_flags():
    text = _text()
    assert "set -euo pipefail" in text
    assert 'SERVICE="${SERVICE:-papyrus-api}"' in text
    assert 'REGION="${REGION:-us-central1}"' in text
    for flag in (
        "--execution-environment gen2",
        "--cpu 4",
        "--memory 4Gi",
        "--concurrency 1",
        "--timeout 600",
        "--max-instances 10",
        "--min-instances 0",
        "--allow-unauthenticated",
    ):
        assert flag in text, flag


def test_script_sets_env_and_the_database_secret():
    text = _text()
    assert "PAPYRUS_HOSTED=1" in text
    assert "PAPYRUS_MAX_SECONDS=540" in text
    # The app's guard against billing a request the platform already timed out.
    assert "PAPYRUS_REQUEST_TIMEOUT=600" in text and "--timeout 600" in text
    assert "WEB_CONCURRENCY=1" in text
    assert "PAPYRUS_MAX_ARCHIVE_BYTES=83886080" in text
    assert "DATABASE_URL=papyrus-database-url:latest" in text


def test_script_does_not_set_the_engine_key_or_leak_secrets():
    text = _text()
    assert "PAPYRUS_API_KEY" not in text
    assert "echo $DATABASE_URL" not in text and 'echo "$DATABASE_URL' not in text
    assert not re.search(r"set\s+-\w*x|set\s+-o\s+xtrace", text)
    assert not re.search(r"\bprintenv\b|(^|[;&|\s])env(\s|$)", text, re.M)
    assert "versions access" not in text


def test_script_never_creates_the_database_secret():
    # The founder creates it from the real connection string (checklist step 2).
    assert "secrets create" not in _text()


def test_dockerfile_installs_the_hosted_extra():
    assert '".[api,hosted]"' in DOCKERFILE.read_text(encoding="utf-8")


def test_hosted_extra_is_declared():
    assert 'hosted = ["psycopg[binary]>=3.2"]' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_checklist_has_eight_steps_and_exact_values():
    text = CHECKLIST.read_text(encoding="utf-8")
    for needle in (
        "papyrus-database-url",
        "roles/secretmanager.secretAccessor",
        "scripts/migrate.py",
        "https://papyrus-web.vercel.app/api/auth/callback/github",
        "AUTH_GITHUB_ID",
        "AUTH_GITHUB_SECRET",
        "AUTH_SECRET",
        "PROJECT=papyrus-engine ./deploy/cloudrun-api.sh",
        "scripts/deploy_site.sh",
        "scripts/invite.py",
        "scripts/smoke_api.sh",
        "scripts/dev_stats.py",
        "gcloud alpha monitoring policies create",
        "gcloud billing budgets create",
    ):
        assert needle in text, needle
    steps = re.findall(r"^## (\d)\. ", text, re.M)
    assert steps == [str(n) for n in range(1, 9)]


def test_checklist_alert_policies_are_valid_json():
    text = CHECKLIST.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)```", text, re.S)
    assert len(blocks) == 2
    for block in blocks:
        policy = json.loads(block)
        cond = policy["conditions"][0]["conditionThreshold"]
        assert "run.googleapis.com/request_count" in cond["filter"]
        assert 'response_code_class="5xx"' in cond["filter"]
        assert "run.googleapis.com/request_count" in cond["denominatorFilter"]
        assert cond["thresholdValue"] == 0.01
        assert cond["duration"] == "900s"
    services = {json.loads(b)["conditions"][0]["conditionThreshold"]["filter"] for b in blocks}
    assert any("papyrus-engine" in s for s in services) and any("papyrus-api" in s for s in services)


def test_checklist_smoke_test_uses_test_key_variable():
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "PAPYRUS_TEST_KEY" in text and "PAPYRUS_API_URL" in text
    assert "PAPYRUS_KEY=" not in text


def test_checklist_never_types_secrets_inline():
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "read -rs PAPYRUS_TEST_KEY" in text and "read -rs DATABASE_URL" in text
    assert "pap_live_" not in text
    assert not re.search(r"postgres(ql)?://", text)
    assert not re.search(r"^\s*(DATABASE_URL|PAPYRUS_TEST_KEY)=", text, re.M)


def test_cpu_throttling_stays_default_and_the_checklist_says_why():
    assert "cpu-throttling" not in _text()
    text = CHECKLIST.read_text(encoding="utf-8")
    assert "before it sends the response, so `--no-cpu-throttling`\nis not required" in text


def test_checklist_names_the_alert_files_and_invites_by_request():
    text = CHECKLIST.read_text(encoding="utf-8")
    prose = text.split("## 7.")[1].split("```json")[0]
    assert "`alert-engine.json`" in prose and "`alert-api.json`" in prose
    step8 = text.split("## 8.")[1]
    assert "python scripts/invite.py --request <id>" in step8
