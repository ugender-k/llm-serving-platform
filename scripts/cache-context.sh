#!/usr/bin/env bash
# Run on an idle compact lab. Replacing its single pod interrupts traffic.
set -euo pipefail
cd "$(dirname "$0")/.."
lab_helm() { helm --kube-context kind-inference -n lab "$@"; }
lab_kube() { kubectl --context kind-inference -n lab "$@"; }
mkdir -p runs
study=$(mktemp -d runs/context-XXXXXXXX)
echo "Writing $study"
lab_helm get values lab -o json > "$study/values.json"
python3 - "$study/values.json" <<'PY'
import json, sys
v = json.load(open(sys.argv[1]))
if (v.get('maxSeqs'), v.get('maxLen'), str(v.get('kv')), v.get('offline')) != (1,1024,'134217728',True):
    sys.exit('Expected compact offline profile')
PY
revision=$(lab_helm status lab -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["version"])')
forward=
restore=false
stop_forward() {
  if [[ -n "$forward" ]]; then
    kill "$forward" 2>/dev/null || true
    wait "$forward" 2>/dev/null || true
    forward=
  fi
}
cleanup() {
  stop_forward
  if $restore; then
    lab_helm rollback lab "$revision" --wait --timeout 8m
  fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM
measure() {
  local seq=$1 port
  kubectl --context kind-inference -n lab port-forward --address 127.0.0.1 svc/inference :8000 > "$study/$seq.log" 2>&1 &
  forward=$!
  for i in {1..60}; do
    kill -0 "$forward"
    port=$(sed -n 's/^Forwarding from 127.0.0.1:\([0-9]*\) .*/\1/p' "$study/$seq.log")
    [[ -n "$port" ]] && break
    sleep 1
  done
  test -n "$port"
  python3 -m benchmarks.cache_context "$seq" "$study/$seq.csv" --url "http://127.0.0.1:$port"
  stop_forward
}
case "${1:-forward}" in
  forward) sizes=(32 128) ;;
  reverse) sizes=(128 32) ;;
  *) echo 'Expected forward or reverse' >&2; exit 2 ;;
esac
restore=true
for mib in "${sizes[@]}"; do
  lab_helm upgrade lab k8s --reuse-values --set maxSeqs=2 \
    --set-string kv="$((mib*1024*1024))" --wait --timeout 5m
  lab_kube rollout status deployment/inference --timeout=5m
  measure "$mib"
done
