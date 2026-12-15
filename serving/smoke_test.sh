#!/usr/bin/env bash
set -eu
base="http://${1:-127.0.0.1}:${2:-8000}"
for i in {1..180}; do
  if curl -fs --max-time 3 "$base/health" >/dev/null; then
    curl -fsS --max-time 180 "$base/v1/chat/completions" -H 'Content-Type: application/json' \
      -d '{"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"Capital of France? Answer in one word."}],"max_tokens":16,"temperature":0}' |
      python3 -c 'import sys,json; s=json.load(sys.stdin)["choices"][0]["message"]["content"]; print(s); sys.exit(0 if "paris" in s.lower() else 1)'
    exit $?
  fi
  sleep 3
done
echo "Health timeout" >&2
exit 1
