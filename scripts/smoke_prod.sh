#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <frontend_base_url> <backend_api_base_url>"
  exit 1
fi

: "${ADVISOR_API_SECRET:?Set the shared API secret in your shell}"
FRONTEND_URL="${1%/}"
API_BASE="${2%/}"
auth=(-H "Authorization: Bearer ${ADVISOR_API_SECRET}" -H 'X-Advisor-Owner: github:smoke-test')
json=(-H 'Content-Type: application/json')

start() {
  jq -nc --arg scenario "$1" \
    '{estimated_kwh:500, threshold:40, zone:"SE-SE3", demo_scenario:$scenario}' |
    curl -fsS --max-time 100 "${auth[@]}" "${json[@]}" --data-binary @- "${API_BASE}/decisions/start"
}

finish() {
  curl -fsS --max-time 100 "${auth[@]}" "${json[@]}" \
    --data '{"manager_id":"smoke-test"}' "${API_BASE}/decisions/$1/$2"
}

curl -fsS --max-time 100 "${API_BASE}/health" | jq -e '.status == "ok" and .storage_mode == "postgres"' > /dev/null
echo "Postgres health passed"

start clean_local | jq -e '.status == "completed" and .execution_mode == "local"' > /dev/null
echo "Local decision passed"

route_id="$(start routeable_dirty | jq -er 'select(.status == "awaiting_approval") | .decision_id')"
finish "$route_id" route | jq -e '.status == "completed" and .execution_mode == "routed"' > /dev/null
csv="$(curl -fsS --max-time 100 "${auth[@]}" "${API_BASE}/decisions/${route_id}/audit.csv")"
grep -q 'decision_id,status' <<< "$csv"
grep -q 'synthetic' <<< "$csv"
echo "Route approval and audit passed"

postpone_id="$(start non_routeable_dirty | jq -er 'select(.status == "awaiting_approval") | .decision_id')"
finish "$postpone_id" postpone | jq -e '.status == "postponed"' > /dev/null
echo "Postponement passed"

curl -fsS --max-time 20 "${FRONTEND_URL}/api/auth/providers" | jq -e 'has("google") or has("github")' > /dev/null
echo "Frontend providers passed"
