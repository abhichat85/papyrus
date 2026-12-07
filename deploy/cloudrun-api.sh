#!/usr/bin/env bash
# Deploy the Papyrus Dev API (hosted mode) to Google Cloud Run.
#
#   PROJECT=papyrus-engine ./deploy/cloudrun-api.sh
#
# A second service beside papyrus-engine, built from the same Dockerfile.
# Needs the Google Cloud CLI, signed in (`gcloud auth login`), and the
# Secret Manager secret `papyrus-database-url` to exist already (see
# deploy/DEV-BETA.md, step 2). Safe to run again: it updates the same service.
#
# Why these settings:
#   PAPYRUS_HOSTED=1
#       Turns on accounts, keys, quotas and usage records. Without it the
#       image behaves as the plain engine.
#   DATABASE_URL (from Secret Manager)
#       The Postgres connection string. Only ever passed as a secret
#       reference, never as plain text, and never printed here.
#   Engine key
#       Not set. Callers bring their own Papyrus keys, which the app checks
#       against the database, so the service allows unauthenticated
#       invocation at the Cloud Run level.
#   --cpu 4 / --memory 4Gi / --concurrency 1 / WEB_CONCURRENCY=1
#       One conversion per instance, with a whole instance's CPU behind it.
#   --timeout 600 / PAPYRUS_MAX_SECONDS=540
#       Documents of up to 50 pages can take minutes. The conversion budget
#       stops 60 s before the request times out, so a slow one ends as a
#       clean 504 timeout instead of a dropped connection.
#   PAPYRUS_REQUEST_TIMEOUT=600
#       The same 600 s, told to the app: a response that only arrives within
#       10 s of it (the platform has sent the client its own 504) bills 0
#       and is recorded as a 504.
#   PAPYRUS_MAX_ARCHIVE_BYTES=83886080
#       80 MB: what one archive may inflate to, nested archives included,
#       with each member also held to the plan's file limit. The 400 MB
#       default, at roughly 13 times its size in memory to convert, would
#       outgrow the instance's 4 GiB; 80 MB stays near a quarter of it.
#   --max-instances 10
#       The spend cap, and the ceiling on conversions in flight. The app
#       also allows at most 3 Free conversions at once across the service.
#   --min-instances 0
#       Nothing is billed while idle.
#   --execution-environment gen2
#       Faster CPU-bound conversion than gen1 (measured for papyrus-engine).

set -euo pipefail

PROJECT="${PROJECT:?set PROJECT to your GCP project id, e.g. PROJECT=papyrus-engine $0}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-papyrus-api}"
SECRET=papyrus-database-url

cd "$(dirname "$0")/.."

gcloud config set project "$PROJECT" >/dev/null
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

# The founder creates this secret from the real connection string; it is
# never generated or read back here.
if ! gcloud secrets describe "$SECRET" >/dev/null 2>&1; then
  echo "Secret $SECRET does not exist in project $PROJECT." >&2
  echo "Create it first: see deploy/DEV-BETA.md, step 2." >&2
  exit 1
fi

# Cloud Run's default runtime identity must be able to read it, and runs
# `--source` builds (same as the engine deploy).
NUMBER="$(gcloud projects describe "$PROJECT" --format='value(projectNumber)')"
# The service runs as its own account with nothing but read access to its
# secrets (least privilege); the default compute account only builds.
RUNTIME_SA="${RUNTIME_SA:-papyrus-run@${PROJECT}.iam.gserviceaccount.com}"
if ! gcloud iam service-accounts describe "$RUNTIME_SA" --project "$PROJECT" >/dev/null 2>&1; then
  gcloud iam service-accounts create "${RUNTIME_SA%%@*}" --project "$PROJECT" \
    --display-name "Papyrus Cloud Run runtime" >/dev/null
fi
gcloud secrets add-iam-policy-binding "$SECRET" \
  --member="serviceAccount:${RUNTIME_SA}" \
  --role=roles/secretmanager.secretAccessor >/dev/null
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="serviceAccount:${NUMBER}-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder --condition=None >/dev/null

gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --service-account "$RUNTIME_SA" \
  --allow-unauthenticated \
  --cpu 4 --memory 4Gi \
  --concurrency 1 --min-instances 0 --max-instances 10 \
  --timeout 600 --execution-environment gen2 \
  --set-env-vars "PAPYRUS_HOSTED=1,PAPYRUS_MAX_SECONDS=540,PAPYRUS_MAX_ARCHIVE_BYTES=83886080,PAPYRUS_REQUEST_TIMEOUT=600,WEB_CONCURRENCY=1" \
  --set-secrets "DATABASE_URL=papyrus-database-url:latest"

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(status.url)')"

echo
echo "API deployed. Check it: curl -fsS \"$URL/health\""
echo "Give this address to beta developers privately; keep it out of public copy."
