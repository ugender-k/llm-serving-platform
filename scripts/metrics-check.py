"""Query the dedicated lab through Kubernetes API service proxies."""
import json
import subprocess
import time
import urllib.parse
from pathlib import Path

K = ["kubectl", "--context", "kind-inference", "-n", "lab", "--request-timeout=15s"]


def proxy(service, path):
    url = f"/api/v1/namespaces/lab/services/http:{service}/proxy/{path}"
    return subprocess.check_output(K+["get","--raw",url],text=True)


def query(expr):
    response = json.loads(proxy("prometheus-operated:9090", "api/v1/query?"+urllib.parse.urlencode({"query":expr})))
    if response["status"] != "success":
        raise ValueError(response)
    return [item["value"][1] for item in response["data"]["result"]]


def main():
    dashboard = json.loads(Path("k8s/dashboard.json").read_text())
    for _ in range(36):
        if "1" in query('up{namespace="lab",service="inference"}'):
            break
        time.sleep(5)
    else:
        raise SystemExit("No healthy inference scrape")
    print("Inference scrape healthy")
    for panel in dashboard["panels"]:
        print(panel["title"], query(panel["targets"][0]["expr"]))
    database = json.loads(proxy("monitor-grafana:http-web", "api/health"))["database"]
    if database != "ok":
        raise SystemExit("Grafana database unavailable")
    print("Grafana database healthy")


if __name__ == "__main__":
    main()
