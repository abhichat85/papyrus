#!/usr/bin/env bash
# Deploy the Papyrus site (web/) to Vercel, and refuse to call it done until
# the live site really serves the converter's samples.
#
#   ./scripts/deploy_site.sh
#   SITE_URL=https://staging.example.com ./scripts/deploy_site.sh
#
# Needs the Vercel CLI, signed in, with the project linked in web/.vercel/
# (gitignored). Uses `python` from PATH (override with PYTHON=...), so activate
# the project venv first.
#
# Why this exists: web/public/samples/ is generated and gitignored, so a deploy
# from a clean checkout shipped without it and the converter's sample buttons
# 404'd until a redeploy (2026-12-05). This script rebuilds the samples, checks
# each one is on disk, deploys, then fetches the pages and every sample live.
# The CDN can serve a cached 404 for a minute after a deploy, so each URL is
# retried before it counts as a failure. Nothing here prints the environment.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python}"
SITE_URL="${SITE_URL:-https://papyrus-web.vercel.app}"
SITE_URL="${SITE_URL%/}"
SAMPLES_DIR="$ROOT/web/public/samples"

# The names come from make_samples.py itself (every `save(OUT / "name.ext")`), so a
# new sample is checked without editing this script.
list_samples() {
  sed -n 's/^[[:space:]]*[A-Za-z_]*\.save(OUT \/ "\([^"]*\)").*/\1/p' "$ROOT/scripts/make_samples.py"
}

# `deploy_site.sh --list-samples` prints the names and stops (used by tests).
if [ "${1:-}" = "--list-samples" ]; then
  list_samples
  exit 0
fi

echo "Building samples"
"$PYTHON" "$ROOT/scripts/make_samples.py"

SAMPLES=()
while IFS= read -r name; do
  SAMPLES+=("$name")
done < <(list_samples)

if [ "${#SAMPLES[@]}" -eq 0 ]; then
  echo "No samples found in scripts/make_samples.py" >&2
  exit 1
fi
for name in "${SAMPLES[@]}"; do
  if [ ! -s "$SAMPLES_DIR/$name" ]; then
    echo "Missing sample: web/public/samples/$name; not deploying" >&2
    exit 1
  fi
done
echo "All ${#SAMPLES[@]} samples present"

echo "Deploying to Vercel"
(cd "$ROOT/web" && vercel deploy --prod --yes)

check() {
  local url="$1" code="" attempt
  for attempt in 1 2 3 4 5; do
    code="$(curl --compressed -s -o /dev/null -w '%{http_code}' --max-time 60 "$url" || true)"
    if [ "$code" = "200" ]; then
      echo "ok   200 $url"
      return 0
    fi
    [ "$attempt" -lt 5 ] && sleep 10
  done
  echo "FAIL ${code:-000} $url" >&2
  return 1
}

failed=0
for path in / /convert $(printf '/samples/%s ' "${SAMPLES[@]}"); do
  check "$SITE_URL$path" || failed=1
done

if [ "$failed" -ne 0 ]; then
  echo "Deploy finished but the live site is not serving everything above" >&2
  exit 1
fi
echo "Deployed and verified: $SITE_URL"
