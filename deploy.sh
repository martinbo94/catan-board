#!/bin/bash
# Build and deploy the Slack bot to Google Cloud Run.
#
# Optional: the board generator runs locally without any of this (see README).
# All project-specific values come from the environment or a .env file; see
# .env.example. Authenticate first with `gcloud auth login`.
set -euo pipefail

if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID (see .env.example)}"
: "${GCS_BUCKET_NAME:?Set GCS_BUCKET_NAME (see .env.example)}"
: "${CLOUD_RUN_SERVICE_ACCOUNT:?Set CLOUD_RUN_SERVICE_ACCOUNT (see .env.example)}"
ARTIFACT_REGION="${ARTIFACT_REGION:-europe-west1}"
ARTIFACT_REPOSITORY="${ARTIFACT_REPOSITORY:-slackbots}"
CLOUD_RUN_REGION="${CLOUD_RUN_REGION:-europe-north1}"
CLOUD_RUN_SERVICE="${CLOUD_RUN_SERVICE:-catan}"
IMAGE_NAME="${IMAGE_NAME:-${CLOUD_RUN_SERVICE}}"

IMAGE="${ARTIFACT_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${ARTIFACT_REPOSITORY}/${IMAGE_NAME}:latest"

echo "Building and pushing ${IMAGE}..."
gcloud builds submit --project "${GCP_PROJECT_ID}" --tag "${IMAGE}"

echo "Deploying to Cloud Run..."
# --allow-unauthenticated: Slack must reach /slack/events; requests are verified
# with the Slack signing secret, and /api/generate requires CATAN_API_KEY.
gcloud run deploy "${CLOUD_RUN_SERVICE}" \
  --project "${GCP_PROJECT_ID}" \
  --image "${IMAGE}" \
  --platform managed \
  --region "${CLOUD_RUN_REGION}" \
  --service-account "${CLOUD_RUN_SERVICE_ACCOUNT}" \
  --allow-unauthenticated \
  --max-instances=3 \
  --set-env-vars="GCS_BUCKET_NAME=${GCS_BUCKET_NAME},GCP_PROJECT_ID=${GCP_PROJECT_ID}"

echo "Service URL:"
gcloud run services describe "${CLOUD_RUN_SERVICE}" --project "${GCP_PROJECT_ID}" \
  --region "${CLOUD_RUN_REGION}" --format='value(status.url)'
