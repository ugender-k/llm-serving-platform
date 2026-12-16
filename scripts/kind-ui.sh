#!/usr/bin/env bash
# Start the local UI and both loopback tunnels. Stop only our own processes.
set -euo pipefail
cd "$(dirname "$0")/.."
pids=()
cleanup() {
  for child in "${pids[@]}"; do kill "$child" 2>/dev/null || true; done
}
trap cleanup EXIT
trap 'exit 130' INT TERM
for pair in inference:8000:8000 monitor-grafana:3000:80; do
  kubectl --context kind-inference -n lab port-forward --address 127.0.0.1 "service/${pair%%:*}" "${pair#*:}" &
  pids+=("$!")
done
if kubectl --context kind-inference -n lab get pods -l app=inference \
    -o jsonpath='{.items[*].spec.containers[*].args}' | grep -q -- '--otlp-traces-endpoint'; then
  export VITE_TRACING=true
fi
cd playground
if [[ ! -x node_modules/.bin/vite ]]; then npm ci; fi
DEMO_TARGET=local node_modules/.bin/vite --host 127.0.0.1 --strictPort &
pids+=("$!")
while true; do
  sleep 2
  for child in "${pids[@]}"; do
    kill -0 "$child" 2>/dev/null || { echo "One listener exited. Check ports or restart after pod replacement." >&2; exit 1; }
  done
done
