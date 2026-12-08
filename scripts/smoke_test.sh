#!/usr/bin/env bash
# Exercise a running Piazza deployment and print evidence.
#
#   Create data:   ./scripts/smoke_test.sh http://BASE_URL
#   Verify a post: ./scripts/smoke_test.sh http://BASE_URL POST_ID
#
# Uses a throwaway account (smoke@example.com). Re-running reuses it.
set -euo pipefail

BASE_URL="${1:?usage: $0 BASE_URL [POST_ID]}"
POST_ID="${2:-}"
EMAIL="${SMOKE_EMAIL:-smoke@example.com}"
PASSWORD="${SMOKE_PASSWORD:-smoke-test-password}"

json() { python3 -c "import sys, json; print(json.load(sys.stdin)$1)"; }

echo "== GET /health"
curl -fsS "$BASE_URL/health"; echo

echo "== POST /auth/register (201 first time, 409 if it already exists)"
curl -sS -o /dev/null -w "%{http_code}\n" -X POST "$BASE_URL/auth/register" \
  -H "Content-Type: application/json" -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}"

echo "== POST /auth/login"
TOKEN=$(curl -fsS -X POST "$BASE_URL/auth/login" -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\"}" | json '["access_token"]')
echo "token received (${#TOKEN} chars)"

echo "== Request without token (expect 401)"
curl -sS -o /dev/null -w "%{http_code}\n" "$BASE_URL/posts"

if [[ -z "$POST_ID" ]]; then
  EXPIRES=$(python3 -c "from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc)+timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ'))")
  echo "== POST /posts"
  RESPONSE=$(curl -fsS -X POST "$BASE_URL/posts" -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"title\":\"Persistence check\",\"body\":\"Created at $(date -u +%FT%TZ)\",\"topics\":[\"Tech\"],\"expires_at\":\"$EXPIRES\"}")
  echo "$RESPONSE"
  POST_ID=$(echo "$RESPONSE" | json '["id"]')
  echo ">>> Record this POST_ID for later checks: $POST_ID"
fi

echo "== GET /posts/$POST_ID"
curl -fsS "$BASE_URL/posts/$POST_ID" -H "Authorization: Bearer $TOKEN"; echo
