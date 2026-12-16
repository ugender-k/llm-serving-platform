#!/usr/bin/env bash
# Run inside the ready server container so no host port needs to be open.
set -euo pipefail
kubectl --context kind-inference -n lab wait pod -l app=inference --for=condition=Ready --timeout=20m
kubectl --context kind-inference -n lab exec -i service/inference -- python3 - <<'PY'
import json
from urllib.request import Request,urlopen
body={"model":"Qwen/Qwen2.5-1.5B-Instruct","messages":[{"role":"user","content":"Capital of France? Answer in one word."}],"max_tokens":16,"temperature":0}
req=Request("http://127.0.0.1:8000/v1/chat/completions",json.dumps(body).encode(),{"Content-Type":"application/json"})
with urlopen(req,timeout=180) as response:
    answer=json.load(response)["choices"][0]["message"]["content"]
print(answer)
if "paris" not in answer.lower():
    raise SystemExit("Unexpected answer")
PY
