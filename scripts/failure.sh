set -eu
labctl() { kubectl --context kind-inference -n lab "$@"; }
case "${1:-}" in
  crash)
    labctl get deployment inference >/dev/null
    pod=$(labctl get pods -l app=inference -o jsonpath='{.items[0].metadata.name}')
    labctl delete pod "$pod"
    labctl rollout status deployment/inference --timeout=20m
    labctl get pods -l app=inference
    ;;
  rollback)
    stable=$(labctl get rollout inference -o jsonpath='{.status.stableRS}')
    test -n "$stable"
    test "$(labctl get rollout inference -o jsonpath='{.status.phase}')" = Healthy
    # The candidate cannot become ready. Shorten its deadline for this drill.
    labctl patch rollout inference --type merge -p '{"spec":{"progressDeadlineSeconds":120,"template":{"spec":{"containers":[{"name":"vllm","image":"llm-serving-platform:phase1-cpu","imagePullPolicy":"Never","command":["sh","-c","exit 1"]}]}}}}'
    for i in {1..72}; do
      if test "$(labctl get rollout inference -o jsonpath='{.status.abort}')" = true; then
        test "$(labctl get rollout inference -o jsonpath='{.status.stableRS}')" = "$stable"
        labctl wait --for=condition=Ready pod -l "rollouts-pod-template-hash=$stable" --timeout=20m
        labctl get rollout inference
        exit 0
      fi
      sleep 5
    done
    echo 'Abort not observed. Restore the last good release.' >&2
    exit 1 ;;
  *) echo 'Expected crash or rollback' >&2; exit 2 ;;
esac
