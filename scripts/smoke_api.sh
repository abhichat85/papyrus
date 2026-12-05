#!/usr/bin/env bash
# Smoke-test a deployed Papyrus API: health, one real conversion with a key,
# and the two 401 paths.
#
#   PAPYRUS_API_URL=https://... PAPYRUS_TEST_KEY=... ./scripts/smoke_api.sh
#
# Never prints the URL's credentials or the key, and never traces commands.
# Uses `python` (or `python3`) from PATH (override with PYTHON=...) to build a tiny .docx on
# the fly; binaries are not committed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -z "${PYTHON:-}" ]; then
  if command -v python >/dev/null 2>&1; then PYTHON=python; else PYTHON=python3; fi
fi

: "${PAPYRUS_API_URL:?PAPYRUS_API_URL is not set}"
: "${PAPYRUS_TEST_KEY:?PAPYRUS_TEST_KEY is not set}"
API="${PAPYRUS_API_URL%/}"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
DOCX="$TMP/smoke.docx"
HEADERS="$TMP/headers"
BODY="$TMP/body"

if ! "$PYTHON" -c '
import sys, docx
d = docx.Document()
d.add_heading("Papyrus smoke test", 1)
d.add_paragraph("One paragraph, converted by the deployed API.")
d.save(sys.argv[1])
' "$DOCX" 2>/dev/null; then
  if [ -s "$ROOT/tests/fixtures/sample.docx" ]; then
    cp "$ROOT/tests/fixtures/sample.docx" "$DOCX"
  else
    echo "Cannot build a test .docx: install python-docx or run tests/make_fixtures.py" >&2
    exit 1
  fi
fi

FAILED=0
pass() { echo "ok   $1"; }
fail() { echo "FAIL $1" >&2; FAILED=1; }

# The key goes to curl through a header file in the private temp dir, never on
# the command line (where `ps` would show it).
auth_file() {
  umask 077
  printf 'Authorization: Bearer %s\n' "$1" > "$TMP/auth"
}

# status_of <curl args...>: prints the HTTP status, keeps headers and body in files.
status_of() {
  curl --compressed -sS -o "$BODY" -D "$HEADERS" -w '%{http_code}' --max-time 60 "$@"
}

# 1. Health, no key.
code="$(status_of "$API/v1/health")" || code=000
if [ "$code" = "200" ]; then pass "health 200"; else fail "health expected 200, got $code"; fi

# 2. A real conversion with the key.
auth_file "$PAPYRUS_TEST_KEY"
code="$(status_of -H "@$TMP/auth" \
  -F "file=@$DOCX" "$API/v1/convert")" || code=000
if [ "$code" != "200" ]; then
  fail "convert expected 200, got $code"
elif ! grep -qi '^x-papyrus-pages:' "$HEADERS"; then
  fail "convert returned 200 without X-Papyrus-Pages"
else
  pass "convert 200 with X-Papyrus-Pages"
fi

# An error body must have the documented shape.
error_shape_ok() {
  "$PYTHON" -c '
import json, sys
d = json.load(open(sys.argv[1]))
sys.exit(0 if all(k in d for k in ("error", "code", "detail", "request_id")) else 1)
' "$BODY" 2>/dev/null
}

# 3. No key.
code="$(status_of -F "file=@$DOCX" "$API/v1/convert")" || code=000
if [ "$code" != "401" ]; then
  fail "missing key expected 401, got $code"
elif ! error_shape_ok; then
  fail "missing key 401 is not in the error shape"
else
  pass "missing key 401 in the error shape"
fi

# 4. A well-formed key that does not exist (pap_live_ + 43 base62), then a
# malformed one. Both must be 401 in the error shape.
check_rejected() {
  auth_file "$2"
  code="$(status_of -H "@$TMP/auth" -F "file=@$DOCX" "$API/v1/convert")" || code=000
  if [ "$code" != "401" ]; then
    fail "$1 expected 401, got $code"
  elif ! error_shape_ok; then
    fail "$1 401 is not in the error shape"
  else
    pass "$1 401 in the error shape"
  fi
}
check_rejected "unknown key" "pap_live_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
check_rejected "malformed key" "pk_live_not_a_real_key"

if [ "$FAILED" -ne 0 ]; then
  echo "Smoke test FAILED" >&2
  exit 1
fi
echo "Smoke test passed"
