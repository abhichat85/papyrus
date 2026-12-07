#!/usr/bin/env bash
# Deploy the Papyrus engine to Google Cloud Run.
#
#   PROJECT=my-gcp-project ./deploy/cloudrun.sh
#
# Needs the Google Cloud CLI, signed in (`gcloud auth login`), and a project
# with billing enabled. Builds the repo's Dockerfile with Cloud Build, so no
# local Docker is needed. Safe to run again: it updates the same service.
#
# Why these settings:
#   --cpu 2 / WEB_CONCURRENCY=2 / --concurrency 2
#       Conversion is CPU-bound and one document per process, so each
#       instance runs two processes and accepts two requests at a time.
#   --max-instances 3
#       The spend cap: at most six conversions in flight, whatever the
#       traffic. Raise it once real numbers say so.
#   --min-instances 0
#       Nothing is billed while idle. The first request after a quiet spell
#       waits a few extra seconds for the PDF layout model to load.
#   --execution-environment gen2
#       Measured 2026-12-05 on a 100-page PDF, one conversion at a time:
#       ~0.8 s a page on gen2 against ~1.0 s on gen1 (a fast laptop does
#       0.23 s). Two conversions sharing the instance are slower still.
#   PAPYRUS_MAX_PDF_PAGES=40 / PAPYRUS_MAX_SECONDS=40
#       The request times out at 60 s, and a conversion keeps running after
#       that, holding its worker, so every conversion must finish well
#       inside it. 40 pages is ~32 s alone; the 40 s budget catches the
#       rest (a busy instance, heavy pages, a big archive) by stopping at
#       the page or file it reached. Either way the visitor gets what was
#       converted, with a note saying where it stopped.
#   PAPYRUS_MAX_FILE_BYTES=4194304
#       Uploads arrive through the Vercel web route, which caps bodies at
#       4.5 MB; matching it makes the error message name the real limit.
#   PAPYRUS_MAX_ARCHIVE_BYTES=33554432
#       32 MB: what one archive may inflate to, across every archive nested
#       inside it, with each member also held to the 4 MB file limit.
#       Converting text costs roughly 13 times its size in memory, so the
#       400 MB default would let one 4 MB upload outgrow the instance's
#       2 GiB; 32 MB keeps two conversions well inside it.
#   PAPYRUS_API_KEY (from Secret Manager)
#       Only the web proxy, which holds the same key, can convert. Health
#       and format listing stay open.
#   PAPYRUS_RATE_LIMIT_PER_MINUTE=20
#       Per visitor, per process. With two processes and up to three
#       instances, one visitor can get somewhat more than 20; the instance
#       cap is the hard ceiling.

set -euo pipefail

PROJECT="${PROJECT:?set PROJECT to your GCP project id, e.g. PROJECT=my-project $0}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-papyrus-engine}"
SECRET="${SECRET:-papyrus-engine-key}"

cd "$(dirname "$0")/.."

gcloud config set project "$PROJECT" >/dev/null
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

if ! gcloud secrets describe "$SECRET" >/dev/null 2>&1; then
  echo "Creating the engine key in Secret Manager ($SECRET)…"
  openssl rand -hex 32 | tr -d '\n' | gcloud secrets create "$SECRET" --data-file=- >/dev/null
fi

# Cloud Run's default runtime identity must be able to read the key.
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

# The same identity runs `--source` builds. Projects created since mid-2024
# no longer grant it build rights by default, so the first deploy fails
# with PERMISSION_DENIED without this.
gcloud projects add-iam-policy-binding "$PROJECT" \
  --member="serviceAccount:${NUMBER}-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder --condition=None >/dev/null

gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --service-account "$RUNTIME_SA" \
  --allow-unauthenticated \
  --cpu 2 --memory 2Gi \
  --concurrency 2 --min-instances 0 --max-instances 3 \
  --timeout 60 --execution-environment gen2 \
  --set-env-vars "WEB_CONCURRENCY=2,PAPYRUS_MAX_FILE_BYTES=4194304,PAPYRUS_MAX_PDF_PAGES=40,PAPYRUS_MAX_SECONDS=40,PAPYRUS_MAX_ARCHIVE_MEMBERS=100,PAPYRUS_MAX_ARCHIVE_BYTES=33554432,PAPYRUS_RATE_LIMIT_PER_MINUTE=20" \
  --set-secrets "PAPYRUS_API_KEY=${SECRET}:latest"

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(status.url)')"

echo
echo "Engine deployed: $URL"
curl -fsS "$URL/health" && echo
echo
echo "Point the web app at it (Vercel project papyrus-web, Production):"
echo "  PAPYRUS_API_URL     = $URL"
echo "  PAPYRUS_ENGINE_KEY  = \$(gcloud secrets versions access latest --secret $SECRET)"
echo "then redeploy the web app so it picks them up."
