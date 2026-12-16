#!/usr/bin/env bash
# Three simultaneous short requests, bounded to 144 output tokens in total.
set -euo pipefail
kubectl --context kind-inference -n lab exec -i service/inference -- python3 - <<'PY'
import concurrent.futures
import json
import time
import urllib.request


def ask(i):
    prompt = f"Explain why queues grow when {i+2} users share a single CPU server. Use three sentences."
    body = {"model": "Qwen/Qwen2.5-1.5B-Instruct",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 48}
    req = urllib.request.Request("http://127.0.0.1:8000/v1/chat/completions",
                                 json.dumps(body).encode(), {"Content-Type": "application/json"})
    start = time.monotonic()
    with urllib.request.urlopen(req, timeout=240) as response:
        item = json.load(response)
        if not item["choices"][0]["message"]["content"]:
            raise ValueError("Empty model response")
        print(i, response.status, item["usage"]["completion_tokens"],
              round(time.monotonic()-start, 2), flush=True)


print("request_id status output_tokens seconds", flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    list(pool.map(ask, range(3)))
PY
