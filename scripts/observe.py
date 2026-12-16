"""Verify one inference request through Vite, Loki, Tempo and Prometheus."""
import base64
import json
import secrets
import subprocess
import time
import urllib.parse
import urllib.request

K = ["kubectl", "--context", "kind-inference", "-n", "lab", "--request-timeout=10s"]


def query(service, path, **params):
    url = f"/api/v1/namespaces/lab/services/http:{service}/proxy/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return json.loads(subprocess.check_output(K + ["get", "--raw", url],
                                              stderr=subprocess.PIPE))


def completed(pod):
    expr = 'vllm:e2e_request_latency_seconds_count{namespace="lab",pod="' + pod + '"}'
    rows = query("prometheus-operated:9090", "api/v1/query", query=expr)["data"]["result"]
    return sum(float(item["value"][1]) for item in rows)


def find_span(trace, request_id):
    for batch in trace.get("batches", []):
        for scope in batch.get("scopeSpans", []):
            for span in scope.get("spans", []):
                fields = {a["key"]: next(iter(a["value"].values()))
                          for a in span.get("attributes", [])}
                if (span["name"] == "llm_request"
                        and fields.get("gen_ai.request.id") == request_id
                        and request_id == "chatcmpl-otel-" + base64.b64decode(span["traceId"]).hex()):
                    return fields
    return None


def main():
    pods = json.loads(subprocess.check_output(K + ["get", "pods", "-l", "app=inference", "-o", "json"]))
    if len(pods["items"]) != 1:
        raise SystemExit("Use the single-pod lab profile")
    pod = pods["items"][0]["metadata"]["name"]
    before = completed(pod)
    trace = secrets.token_hex(16)
    payload = dict(model="Qwen/Qwen2.5-1.5B-Instruct", request_id="otel-" + trace,
                   messages=[dict(role="user", content="Capital of France? Reply in one word.")],
                   temperature=0, max_tokens=8)
    req = urllib.request.Request("http://127.0.0.1:5173/v1/chat/completions",
                                 json.dumps(payload).encode(), headers={
        "Content-Type": "application/json",
        "traceparent": f"00-{trace}-{secrets.token_hex(8)}-01"})
    with urllib.request.urlopen(req, timeout=90) as response:
        answer = json.load(response)
    rid = answer["id"]
    if trace not in rid or not answer["choices"][0]["message"]["content"]:
        raise SystemExit("Missing request ID or answer")
    print("Trace ID", trace, flush=True)
    log = span = None
    count = before
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        try:
            if not log:
                expr = '{pod="' + pod + '"} |= "' + rid + '"'
                log = query("loki:3100", "loki/api/v1/query_range", query=expr)["data"]["result"]
            if not span:
                span = find_span(query("tempo:3200", "api/traces/" + trace), rid)
            count = completed(pod)
            if log and span and count > before:
                print("Loki request matched. Pod completions increased by", count-before)
                for key in ("time_in_queue", "time_in_model_prefill", "time_in_model_decode", "e2e"):
                    print(key, round(span["gen_ai.latency." + key] * 1000, 2), "ms")
                return
        except subprocess.CalledProcessError as e:
            if b"NotFound" not in e.stderr and b"404" not in e.stderr:
                raise RuntimeError(e.stderr.decode()) from e
        time.sleep(3)
    raise SystemExit(f"Timeout: logs={bool(log)}, span={bool(span)}, counter={count-before}")


if __name__ == "__main__":
    main()
