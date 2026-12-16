#!/usr/bin/env bash
# Isolated CI cluster only. Do not replace a local model release.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "$(kubectl config current-context)" == kind-inference ]]
k() { kubectl --context kind-inference -n lab "$@"; }
deploy() { helm upgrade --install lab k8s --kube-context kind-inference -n lab -f ci/fixture.yaml "$@"; }
check_phase() {
  for _ in {1..90}; do
    phase=$(k get rollout inference -o jsonpath='{.status.phase}')
    if [[ "$phase" = "$1" ]]; then return; fi
    sleep 3
  done
  k describe rollout inference
  return 1
}
k create namespace lab
bash scripts/metrics.sh
deploy --set autoscale=true
k rollout status deploy/inference --timeout=180s
# Record the actual container termination before restoring the known good release.
for scenario in startup-failure oom; do
  deploy --set autoscale=true --set-string releaseId="$scenario"
  expected=Error:42
  if [[ "$scenario" == oom ]]; then expected=OOMKilled:137; fi
  observed=
  for _ in {1..60}; do
    observed=$(k get pods -l app=inference -o json | python3 -c '
import json,sys
for pod in json.load(sys.stdin)["items"]:
    if pod["metadata"]["annotations"].get("lab/release") != sys.argv[1]:
        continue
    for c in pod["status"].get("containerStatuses", []):
        for key in ("lastState", "state"):
            t = c.get(key, {}).get("terminated")
            if t:
                print(t["reason"], t["exitCode"], sep=":")
' "$scenario")
    if grep -qx "$expected" <<< "$observed"; then break; fi
    sleep 2
  done
  grep -qx "$expected" <<< "$observed"
  deploy --set autoscale=true
  k rollout status deploy/inference --timeout=180s
  echo "Recovered from $scenario ($expected)"
done
old=$(k get pods -l app=inference -o jsonpath='{.items[0].metadata.uid}')
bash scripts/failure.sh crash
k wait pod -l app=inference --for=condition=Ready --timeout=120s
test "$old" != "$(k get pods -l app=inference -o jsonpath='{.items[0].metadata.uid}')"
echo "Recovered after pod deletion"
# The fixture checks the scrape and query syntax. Only Qwen emits vLLM series.
python3 scripts/metrics-check.py
k port-forward service/inference 18081:8000 > /tmp/lab-forward.log 2>&1 &
forward=$!
curl --retry 15 --retry-connrefused --retry-delay 1 -fsS http://localhost:18081/load
k wait deploy/inference --for=jsonpath='{.status.readyReplicas}'=2 --timeout=180s
k get hpa
kill "$forward" || true
echo "Scaled to two ready replicas"
# Remove the fixture workload before switching controllers to avoid selector overlap.
k delete hpa/inference deployment/inference --cascade=foreground
deploy --set canary=true
check_phase Healthy
first=$(k get rollout inference -o jsonpath='{.status.stableRS}')
deploy --set canary=true --set-string releaseId=good
for _ in {1..60}; do [[ -n "$(k get analysisrun -o name)" ]] && break; sleep 3; done
check_phase Healthy
stable=$(k get rollout inference -o jsonpath='{.status.stableRS}')
test "$first" != "$stable"
k get analysisruns
test "$(k get analysisrun -o jsonpath='{.items[0].status.phase}')" = Successful
for scenario in broken slow errors; do
  deploy --set canary=true --set-string releaseId="$scenario"
  check_phase Degraded
  k get analysisruns
  test "$(k get analysisrun --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1].status.phase}')" = Failed
  test "$(k get rollout inference -o jsonpath='{.status.stableRS}')" = "$stable"
  k wait rs/"inference-$stable" --for=jsonpath='{.status.readyReplicas}'=2 --timeout=150s
  echo "$scenario gate restored both stable replicas"
  deploy --set canary=true --set-string releaseId=good
  check_phase Healthy
done
