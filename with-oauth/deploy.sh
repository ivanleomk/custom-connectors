#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before running}"
REGION="${GCP_REGION:-us-west1}"
SERVICE_NAME="${CLOUD_RUN_SERVICE:-pokemon-oauth}"

: "${BASE_URL:?Set BASE_URL (e.g. https://pokemon-oauth-xxxx.us-west1.run.app)}"
: "${GOOGLE_CLIENT_ID:?Set GOOGLE_CLIENT_ID}"
: "${GOOGLE_CLIENT_SECRET:?Set GOOGLE_CLIENT_SECRET}"
: "${SESSION_SECRET:?Set SESSION_SECRET (generate once with: openssl rand -hex 32)}"
: "${GCS_BUCKET:?Set GCS_BUCKET}"
: "${ALLOWED_EMAILS:?Set ALLOWED_EMAILS (comma-separated Google emails)}"

gcloud run deploy "${SERVICE_NAME}" \
  --project="${PROJECT_ID}" \
  --region="${REGION}" \
  --source=. \
  --allow-unauthenticated \
  --set-env-vars="BASE_URL=${BASE_URL},GOOGLE_CLIENT_ID=${GOOGLE_CLIENT_ID},GOOGLE_CLIENT_SECRET=${GOOGLE_CLIENT_SECRET},SESSION_SECRET=${SESSION_SECRET},GCS_BUCKET=${GCS_BUCKET},ALLOWED_EMAILS=${ALLOWED_EMAILS}"
