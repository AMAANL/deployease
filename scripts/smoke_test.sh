#!/usr/bin/env bash
set -euo pipefail

API_URL="${API_URL:-http://localhost:8000}"
REPO_URL="${REPO_URL:-https://github.com/AMAANL/deployease}"
EMAIL="smoke-$(date +%s)@example.com"
PASS="SmokePass123!"

RESULTS=()
record() {
  RESULTS+=("$1|$2|$3")
}

echo "==> Checking API health..."
curl -sf "$API_URL/health" >/dev/null

echo "==> Registering test user: $EMAIL"
TOKEN=$(curl -sf -X POST "$API_URL/api/auth/signup" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASS\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

test_sample() {
  local label="$1"
  local root_dir="$2"
  local expect="$3"
  local name="smoke-${label}"

  echo "==> Creating project: $name ($root_dir)"
  local proj_json
  proj_json=$(curl -sf -X POST "$API_URL/api/projects" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d "{\"name\":\"$name\",\"repo_url\":\"$REPO_URL\",\"branch\":\"week-08\",\"root_directory\":\"$root_dir\"}")
  local pid slug
  pid=$(echo "$proj_json" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
  slug=$(echo "$proj_json" | python3 -c "import sys,json; print(json.load(sys.stdin)['slug'])")

  echo "==> Triggering deploy for $slug..."
  local dep_id
  dep_id=$(curl -sf -X POST "$API_URL/api/projects/$pid/deployments" \
    -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")

  local status="queued"
  for _ in $(seq 1 90); do
    status=$(curl -sf "$API_URL/api/deployments/$dep_id" \
      -H "Authorization: Bearer $TOKEN" | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])")
    if [[ "$status" == "running" || "$status" == "failed" ]]; then
      break
    fi
    sleep 2
  done

  if [[ "$status" == "running" ]]; then
    local body=""
    body=$(curl -sf --max-time 10 "http://${slug}.localtest.me/" || true)
    if echo "$body" | grep -qi "$expect"; then
      record "$label" "PASS" "http://${slug}.localtest.me responded"
    else
      record "$label" "FAIL" "unexpected body: ${body:0:60}"
    fi
  else
    record "$label" "FAIL" "deployment ended in status=$status"
  fi

  echo "==> Cleaning up $slug..."
  curl -sf -X DELETE "$API_URL/api/projects/$pid" -H "Authorization: Bearer $TOKEN" >/dev/null || true
}

# Quota is 3 per user — run in batches by deleting each before creating the next.
test_sample "node-express" "sample-apps/node-express" "Express"
test_sample "react-vite" "sample-apps/react-vite" "React"
test_sample "python-flask" "sample-apps/python-flask" "Flask"
test_sample "python-fastapi" "sample-apps/python-fastapi" "FastAPI"
test_sample "custom-dockerfile" "sample-apps/custom-dockerfile" "Dockerfile"

echo ""
echo "============================================"
printf "%-20s | %-6s | %s\n" "SAMPLE" "RESULT" "DETAIL"
echo "--------------------------------------------"
for row in "${RESULTS[@]}"; do
  IFS='|' read -r s r d <<< "$row"
  printf "%-20s | %-6s | %s\n" "$s" "$r" "$d"
done
echo "============================================"

if printf '%s\n' "${RESULTS[@]}" | grep -q '|FAIL|'; then
  exit 1
fi
