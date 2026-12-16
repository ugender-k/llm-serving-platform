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
# A service forward attaches to one pod. Reconnect after a Helm rollout.
forward_service() {
  local pair=$1 child="" started
  trap 'kill "$child" 2>/dev/null || true; exit 0' INT TERM
  while true; do
    started=$SECONDS
    kubectl --context kind-inference -n lab port-forward --address 127.0.0.1 \
      "service/${pair%%:*}" "${pair#*:}" --pod-running-timeout=5m &
    child=$!
    wait "$child" || true
    if (( SECONDS - started < 2 )); then
      echo "Could not start tunnel for $pair. Check local ports." >&2
      return 1
    fi
    echo "Reconnecting $pair after pod replacement."
    sleep 2
  done
}
for pair in inference:8000:8000 monitor-grafana:3000:80; do
  forward_service "$pair" &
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
