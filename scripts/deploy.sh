set -eu
case "${PROFILE:-lite}" in
 lite) set -- ;;
 standard|full|compact) set -- -f "k8s/$PROFILE.yaml" ;;
 *) exit 2 ;;
esac
if [[ -n "${REVISION:-}" ]]; then set -- "$@" --set-string revision="$REVISION"; fi
if [[ -n "${KV_BYTES:-}" ]]; then set -- "$@" --set-string kv="$KV_BYTES"; fi
helm upgrade --install lab k8s --kube-context kind-inference -n lab "$@" \
 --set-string releaseId="${RELEASE_ID:-initial}" \
 --set-string image="${IMAGE:-llm-serving-platform:phase1-cpu}" --set tracing="${TRACING:-false}" --set autoscale="${HPA:-false}" \
 --set offline="${OFFLINE:-false}"
