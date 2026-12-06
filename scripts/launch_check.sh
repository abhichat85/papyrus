#!/usr/bin/env bash
# Read-only launch check of a live Papyrus site: it only fetches pages and
# converts two generated PDFs; it never writes, signs in or changes anything.
#
#   ./scripts/launch_check.sh
#   SITE_URL=http://127.0.0.1:3473 ./scripts/launch_check.sh
#   read -rs PAPYRUS_TEST_KEY && export PAPYRUS_TEST_KEY
#   PAPYRUS_API_URL=https://... ./scripts/launch_check.sh
#
# Checks:
#   - every URL in /sitemap.xml returns 200 (taken by path, so a staging
#     host is checked against its own pages);
#   - every sample in scripts/make_samples.py returns 200;
#   - a 40-page PDF converts through /api/convert with X-Papyrus-Pages: 40;
#   - the link trick's ?format=md returns Markdown (LINK_TARGET, default one
#     of the site's own samples);
#   - the OG images the pages name return image/png;
#   - Referrer-Policy, X-Content-Type-Options and Strict-Transport-Security
#     are present;
#   - /dashboard redirects when signed out.
# With PAPYRUS_API_URL and PAPYRUS_TEST_KEY set (the key is read from the
# environment only; founder-side, read it with `read -rs PAPYRUS_TEST_KEY` and
# export it), a 50-page PDF must also convert on the Free API inside its
# timeout. The key goes to curl through a header file in a private temp dir,
# never on the command line, and is never printed.
#
# Uses `python` (or `python3`) from PATH (override with PYTHON=...), with
# PyMuPDF installed, to build the PDFs. Exits 1 if any check fails.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [ -z "${PYTHON:-}" ]; then
  if command -v python >/dev/null 2>&1; then PYTHON=python; else PYTHON=python3; fi
fi
SITE_URL="${SITE_URL:-https://papyrus-web.vercel.app}"
SITE_URL="${SITE_URL%/}"
LINK_TARGET="${LINK_TARGET:-$SITE_URL/samples/sample.csv}"
CONVERT_TIMEOUT="${CONVERT_TIMEOUT:-90}"

# Take the key out of the environment first (tracing off while it is expanded),
# so no curl below inherits it; it lives on as a plain, unexported shell variable.
case "$-" in *x*) XTRACE=1 ;; *) XTRACE=0 ;; esac
{ set +x; } 2>/dev/null
API_KEY="${PAPYRUS_TEST_KEY:-}"
unset PAPYRUS_TEST_KEY
[ "$XTRACE" -eq 1 ] && set -x

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
HEADERS="$TMP/headers"
BODY="$TMP/body"

FAILED=0
pass() { echo "ok   $1"; }
fail() { echo "FAIL $1"; FAILED=1; }

# fetch <curl args...>: prints the HTTP status ("000" if curl failed), keeps
# headers and body in files.
fetch() {
  curl --compressed -sS -o "$BODY" -D "$HEADERS" -w '%{http_code}' --max-time 60 "$@" 2>/dev/null || true
}

# header <name>: the last value of a response header, without the CR.
header() {
  grep -i "^$1:" "$HEADERS" | tail -n 1 | sed 's/^[^:]*:[[:space:]]*//' | tr -d '\r'
}

echo "Launch check: $SITE_URL"

# 1. Every sitemap URL.
code="$(fetch "$SITE_URL/sitemap.xml")"
if [ "$code" != "200" ]; then
  fail "sitemap.xml expected 200, got ${code:-000}"
else
  paths="$(grep -o '<loc>[^<]*</loc>' "$BODY" | sed 's|<loc>||; s|</loc>||; s|^https\{0,1\}://[^/]*||')"
  if [ -z "$paths" ]; then
    fail "sitemap.xml lists no URLs"
  else
    total=0
    bad=0
    while IFS= read -r path; do
      [ -z "$path" ] && path="/"
      total=$((total + 1))
      code="$(fetch "$SITE_URL$path")"
      if [ "$code" != "200" ]; then
        fail "sitemap $path expected 200, got ${code:-000}"
        bad=$((bad + 1))
      fi
    done <<< "$paths"
    [ "$bad" -eq 0 ] && pass "sitemap: $total URLs return 200"
  fi
fi

# 2. Every sample (the names come from make_samples.py, as deploy_site.sh does).
samples="$(sed -n 's/^[[:space:]]*[A-Za-z_]*\.save(OUT \/ "\([^"]*\)").*/\1/p' "$ROOT/scripts/make_samples.py")"
if [ -z "$samples" ]; then
  fail "no samples found in scripts/make_samples.py"
else
  total=0
  bad=0
  while IFS= read -r name; do
    total=$((total + 1))
    code="$(fetch "$SITE_URL/samples/$name")"
    if [ "$code" != "200" ]; then
      fail "sample $name expected 200, got ${code:-000}"
      bad=$((bad + 1))
    fi
  done <<< "$samples"
  [ "$bad" -eq 0 ] && pass "samples: $total return 200"
fi

# 3. A 40-page PDF through the site's converter.
make_pdf() { "$PYTHON" "$ROOT/bench/make_long_pdf.py" "$2" --pages "$1" >/dev/null 2>&1; }
if ! make_pdf 40 "$TMP/pages40.pdf"; then
  fail "cannot build the 40-page PDF (needs PyMuPDF: pip install pymupdf)"
else
  code="$(fetch --max-time "$CONVERT_TIMEOUT" -F "file=@$TMP/pages40.pdf" "$SITE_URL/api/convert")"
  pages="$(header x-papyrus-pages)"
  if [ "$code" != "200" ]; then
    fail "40-page PDF through /api/convert expected 200, got ${code:-000}"
  elif [ "$pages" != "40" ]; then
    fail "40-page PDF through /api/convert expected X-Papyrus-Pages: 40, got '${pages:-none}'"
  else
    pass "40-page PDF converts, X-Papyrus-Pages: 40"
  fi
fi

# 4. The link trick's plain-Markdown mode.
# The collapsed `https:/host/...` form is what proxies and browsers send; the
# double-slash form is redirected to it (308).
code="$(fetch "$SITE_URL/${LINK_TARGET/:\/\//:/}?format=md")"
type="$(header content-type)"
if [ "$code" != "200" ]; then
  fail "link trick ?format=md expected 200, got ${code:-000}"
elif ! printf '%s' "$type" | grep -qi '^text/markdown'; then
  fail "link trick ?format=md expected text/markdown, got '${type:-none}'"
elif [ ! -s "$BODY" ]; then
  fail "link trick ?format=md returned an empty body"
else
  pass "link trick ?format=md returns Markdown"
fi

# 5. OG images: the ones the home, formats and a format page name in og:image.
check_og() {
  local page="$1" image ct
  code="$(fetch "$SITE_URL$page")"
  if [ "$code" != "200" ]; then
    fail "OG image: $page expected 200, got ${code:-000}"
    return
  fi
  image="$(grep -o '<meta[^>]*property="og:image"[^>]*>' "$BODY" | head -n 1 | sed 's/.*content="\([^"]*\)".*/\1/' | sed 's|^https\{0,1\}://[^/]*||; s/&amp;/\&/g')"
  if [ -z "$image" ]; then
    fail "OG image: $page names no og:image"
    return
  fi
  code="$(fetch "$SITE_URL$image")"
  ct="$(header content-type)"
  if [ "$code" != "200" ]; then
    fail "OG image $image expected 200, got ${code:-000}"
  elif ! printf '%s' "$ct" | grep -qi '^image/png'; then
    fail "OG image $image expected image/png, got '${ct:-none}'"
  else
    pass "OG image $image is image/png"
  fi
}
check_og /
check_og /formats
check_og /convert/pdf

# 6. Security headers, on the home page.
fetch "$SITE_URL/" >/dev/null
for name in Referrer-Policy X-Content-Type-Options Strict-Transport-Security; do
  value="$(header "$name")"
  if [ -n "$value" ]; then pass "header $name: $value"; else fail "header $name is missing"; fi
done

# 7. /dashboard sends a signed-out visitor away (a redirect, not a page).
code="$(fetch "$SITE_URL/dashboard")"
location="$(header location)"
case "$code" in
  30[1278])
    if [ -n "$location" ]; then pass "/dashboard redirects when signed out ($code)"; else fail "/dashboard redirect has no Location"; fi
    ;;
  *) fail "/dashboard expected a redirect when signed out, got ${code:-000}" ;;
esac

# 8. Optional: a 50-page PDF on the Free API, inside its timeout.
# Tracing (bash -x) is switched off for every line that expands the key, then
# restored. The key was already removed from the environment above.
{ set +x; } 2>/dev/null
HAVE_KEY=0
[ -n "$API_KEY" ] && HAVE_KEY=1
if [ -n "${PAPYRUS_API_URL:-}" ] && [ "$HAVE_KEY" -eq 1 ]; then
  API="${PAPYRUS_API_URL%/}"
  # The key is sent as a bearer token, so never over plain http except to this machine.
  # Bash's own regex sees the whole value, so a newline or any whitespace fails it
  # (a line-based grep would test each line alone and pass "https://ok\nevil").
  https_re='^https://[^[:space:]]+$'
  local_re='^http://(localhost|127\.0\.0\.1)(:[0-9]+)?(/[^[:space:]]*)?$'
  if ! [[ $API =~ $https_re || $API =~ $local_re ]]; then
    fail "Free API: PAPYRUS_API_URL must be https (http only for localhost or 127.0.0.1); the key was not sent"
  elif ! make_pdf 50 "$TMP/pages50.pdf"; then
    fail "cannot build the 50-page PDF (needs PyMuPDF: pip install pymupdf)"
  else
    ( umask 077; printf 'Authorization: Bearer %s\n' "$API_KEY" > "$TMP/auth" )
    API_KEY=""
    [ "$XTRACE" -eq 1 ] && set -x
    code="$(fetch --max-time "$CONVERT_TIMEOUT" -H "@$TMP/auth" -F "file=@$TMP/pages50.pdf" "$API/v1/convert")"
    pages="$(header x-papyrus-pages)"
    if [ "$code" != "200" ]; then
      fail "Free API: 50-page PDF expected 200 inside ${CONVERT_TIMEOUT}s, got ${code:-000}"
    elif [ -z "$pages" ]; then
      fail "Free API: 50-page PDF returned 200 without X-Papyrus-Pages"
    elif [ "$pages" != "50" ]; then
      fail "Free API: 50-page PDF reported X-Papyrus-Pages: $pages, expected 50"
    else
      pass "Free API: 50-page PDF converts inside ${CONVERT_TIMEOUT}s, X-Papyrus-Pages: $pages"
    fi
  fi
else
  echo "skip Free API 50-page check (set PAPYRUS_API_URL and PAPYRUS_TEST_KEY)"
fi
[ "$XTRACE" -eq 1 ] && set -x

if [ "$FAILED" -ne 0 ]; then
  echo "Launch check FAILED"
  exit 1
fi
echo "Launch check passed"
