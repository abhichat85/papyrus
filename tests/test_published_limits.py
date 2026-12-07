"""The limits the site publishes (web/lib/limits.ts, /security) match what runs.

The hosted numbers must equal the env vars deploy/cloudrun.sh sets on Cloud
Run; the Core numbers must equal the defaults in src/papyrus/config.py; and
/security's table must take its figures from limits.ts or from the config.
"""

from __future__ import annotations

import re
from pathlib import Path

from papyrus.config import Limits

ROOT = Path(__file__).resolve().parent.parent
LIMITS_TS = (ROOT / "web" / "lib" / "limits.ts").read_text(encoding="utf-8")
CLOUDRUN = (ROOT / "deploy" / "cloudrun.sh").read_text(encoding="utf-8")
SECURITY_PAGE = (ROOT / "web" / "app" / "security" / "page.tsx").read_text(encoding="utf-8")


def _ts_number(name: str) -> int:
    match = re.search(rf"export const {name}\s*=\s*([0-9 *]+);", LIMITS_TS)
    assert match, f"{name} not found in limits.ts"
    product = 1
    for factor in match.group(1).split("*"):
        product *= int(factor)
    return product


def _ts_string(name: str) -> str:
    match = re.search(rf'export const {name}\s*=\s*"([^"]*)";', LIMITS_TS)
    assert match, f"{name} not found in limits.ts"
    return match.group(1)


def _cloudrun_env() -> dict[str, str]:
    match = re.search(r'--set-env-vars\s+"([^"]+)"', CLOUDRUN)
    assert match, "deploy/cloudrun.sh sets no --set-env-vars"
    return dict(pair.split("=", 1) for pair in match.group(1).split(","))


def _bytes_label(label: str) -> int:
    number, unit = label.split()
    return int(number.replace(",", "")) * {"MB": 1024 * 1024}[unit]


def test_hosted_limits_equal_what_cloud_run_is_configured_with():
    env = _cloudrun_env()
    assert _ts_number("HOSTED_FILE_BYTES") == int(env["PAPYRUS_MAX_FILE_BYTES"])
    assert _ts_number("HOSTED_PDF_PAGES") == int(env["PAPYRUS_MAX_PDF_PAGES"])
    assert _ts_number("HOSTED_SECONDS") == int(env["PAPYRUS_MAX_SECONDS"])
    assert _ts_number("HOSTED_ARCHIVE_MEMBERS") == int(env["PAPYRUS_MAX_ARCHIVE_MEMBERS"])
    assert _ts_number("HOSTED_ARCHIVE_BYTES") == int(env["PAPYRUS_MAX_ARCHIVE_BYTES"])
    assert _ts_number("HOSTED_RATE_PER_MINUTE") == int(env["PAPYRUS_RATE_LIMIT_PER_MINUTE"])


def test_hosted_file_label_matches_the_byte_limit():
    assert _bytes_label(_ts_string("HOSTED_FILE_LABEL")) == _ts_number("HOSTED_FILE_BYTES")
    assert _bytes_label(_ts_string("HOSTED_ARCHIVE_LABEL")) == _ts_number("HOSTED_ARCHIVE_BYTES")


def test_core_labels_equal_the_config_defaults():
    limits = Limits()
    assert _bytes_label(_ts_string("CORE_FILE_LABEL")) == limits.max_file_bytes
    assert int(_ts_string("CORE_PDF_PAGES_LABEL").replace(",", "")) == limits.max_pdf_pages


def test_cloud_run_only_sets_variables_the_engine_reads():
    config_source = (ROOT / "src" / "papyrus" / "config.py").read_text(encoding="utf-8")
    api_source = (ROOT / "src" / "papyrus" / "api" / "main.py").read_text(encoding="utf-8")
    for name in _cloudrun_env():
        if name == "WEB_CONCURRENCY":
            continue
        assert name in config_source or name in api_source, f"{name} is set but never read"


def test_security_page_hard_coded_rows_match_the_engine():
    """Rows not driven by limits.ts are hard-coded text: pin them to config.py,
    and to cloudrun.sh not overriding them (the hosted column repeats the default)."""
    rows = re.findall(
        r'^\s*\["(PAPYRUS_[A-Z_]+)",\s*"[^"]+",\s*([A-Z_]+|"[^"]+"),\s*([A-Z_a-z(]+[A-Z_]*\)?|"[^"]+")\]',
        SECURITY_PAGE,
        re.M,
    )
    assert len(rows) >= 12, rows
    limits = Limits()
    attrs = {
        "PAPYRUS_MAX_ARCHIVE_MEMBERS": limits.max_archive_members,
        "PAPYRUS_MAX_ARCHIVE_BYTES": limits.max_archive_bytes,
        "PAPYRUS_MAX_ARCHIVE_RATIO": limits.max_archive_ratio,
        "PAPYRUS_MAX_SLIDES": limits.max_slides,
        "PAPYRUS_MAX_SHEET_ROWS": limits.max_sheet_rows,
        "PAPYRUS_MAX_SHEET_COLS": limits.max_sheet_cols,
        "PAPYRUS_MAX_TABLE_CELLS": limits.max_table_cells,
        "PAPYRUS_MAX_CSV_ROWS": limits.max_csv_rows,
        "PAPYRUS_MAX_ASSETS": limits.max_assets,
    }
    env = _cloudrun_env()
    checked = 0
    for key, core, hosted in rows:
        if key not in attrs or not core.startswith('"'):
            continue
        text = core.strip('"')
        if "MB" in text:
            expected = _bytes_label(text)
        elif " to 1" in text:
            expected = int(text.split()[0])
        else:
            expected = int(text.replace(",", ""))
        assert expected == attrs[key], f"/security says {key} defaults to {text}"
        assert hosted.strip('"') == text or key in env, f"/security hosted column for {key}"
        if key in env:
            hosted_constant = hosted.startswith(("String(HOSTED_", "HOSTED_"))
            assert hosted_constant, f"{key} is set on Cloud Run but hard-coded"
        checked += 1
    assert checked == len(attrs)


def test_security_page_takes_hosted_figures_from_limits_ts():
    for constant in (
        "HOSTED_FILE_LABEL",
        "HOSTED_PDF_PAGES",
        "HOSTED_SECONDS",
        "HOSTED_ARCHIVE_MEMBERS",
        "HOSTED_ARCHIVE_LABEL",
        "HOSTED_RATE_PER_MINUTE",
        "CORE_FILE_LABEL",
        "CORE_PDF_PAGES_LABEL",
    ):
        assert len(re.findall(rf"\b{constant}\b", SECURITY_PAGE)) >= 2, f"/security does not use {constant}"
    assert '"/lib/limits"' not in SECURITY_PAGE and "@/lib/limits" in SECURITY_PAGE
