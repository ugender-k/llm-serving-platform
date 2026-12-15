#!/usr/bin/env bash
# Phase 1 gate check: confirm the containerized server actually answers a
# real question before moving on to Phase 2 (CI/CD).
set -euo pipefail

HOST="${1:-localhost}"
PORT="${2:-8000}"
BASE="http://${HOST}:${PORT}"

echo "Waiting for ${BASE}/health ..."
for _ in $(seq 1 60); do
  if curl -s -o /dev/null -w "%{http_code}" "${BASE}/health" 2>/dev/null | grep -q 200; then
    echo "Server is up."
    break
  fi
  sleep 2
done

echo "Sending a real test question ..."
curl -s "${BASE}/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "Qwen/Qwen2.5-1.5B-Instruct",
    "messages": [
      {"role": "user", "content": "In one sentence, what is the capital of France and why is it historically significant?"}
    ],
    "max_tokens": 100
  }' | python3 -m json.tool

echo
echo "If you got a coherent answer above, Phase 1 gate is met."
