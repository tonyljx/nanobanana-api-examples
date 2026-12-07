#!/usr/bin/env bash
set -euo pipefail

# Requires: curl, jq
: "${NANOBANANA_API_KEY:?Set NANOBANANA_API_KEY before running this script}"

BASE_URL="${NANOBANANA_BASE_URL:-https://nanobanana-api.com}"
PROMPT="${1:-Keep the bottle shape, replace the background with matte ivory paper and add a soft studio shadow}"
INPUT_IMAGE_URL="${2:?Usage: $0 <prompt> <public_input_image_url>}"
MODEL="${NANOBANANA_MODEL:-google/nano-banana}"
ASPECT_RATIO="${NANOBANANA_ASPECT_RATIO:-4:5}"
POLL_INTERVAL="${POLL_INTERVAL:-2}"
MAX_WAIT="${MAX_WAIT:-180}"

PAYLOAD="$(jq -n \
  --arg prompt "$PROMPT" \
  --arg model "$MODEL" \
  --arg aspectRatio "$ASPECT_RATIO" \
  --arg img "$INPUT_IMAGE_URL" \
  '{prompt: $prompt, model: $model, aspectRatio: $aspectRatio, inputImageUrls: [$img]}')"

echo "Submitting image-to-image edit task (model=${MODEL})..."
SUBMIT_RES="$(curl -sS -X POST "${BASE_URL}/api/ai/image/generate" \
  -H "Authorization: Bearer ${NANOBANANA_API_KEY}" \
  -H "Content-Type: application/json" \
  -d "$PAYLOAD")"

TASK_ID="$(echo "$SUBMIT_RES" | jq -r '.taskId // empty')"
if [[ -z "$TASK_ID" ]]; then
  echo "Submission failed: ${SUBMIT_RES}" >&2
  exit 1
fi

echo "Task accepted: ${TASK_ID} (creditsUsed=$(echo "$SUBMIT_RES" | jq -r '.creditsUsed // "unknown"'))"

ELAPSED=0
while (( ELAPSED < MAX_WAIT )); do
  POLL_RES="$(curl -sS "${BASE_URL}/api/ai/tasks/${TASK_ID}" \
    -H "Authorization: Bearer ${NANOBANANA_API_KEY}")"
  STATUS="$(echo "$POLL_RES" | jq -r '.status')"

  case "$STATUS" in
    0)
      sleep "$POLL_INTERVAL"
      ELAPSED=$(( ELAPSED + POLL_INTERVAL ))
      ;;
    1)
      echo "Completed:"
      echo "$POLL_RES" | jq '{id, status, creditsUsed, completedAt, outputImageUrls: (.outputImageUrls // .imageUrls // [])}'
      exit 0
      ;;
    2)
      echo "Task failed:" >&2
      echo "$POLL_RES" | jq '{id, status, errorCode, errorMessage, creditRefunded}' >&2
      exit 1
      ;;
    *)
      echo "Unexpected response: ${POLL_RES}" >&2
      exit 1
      ;;
  esac
done

echo "Timed out after ${MAX_WAIT}s while waiting for task ${TASK_ID}" >&2
exit 124
