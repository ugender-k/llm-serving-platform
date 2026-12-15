set -eu
case "${PROFILE:-lite}" in
 lite) set -- ;;
 standard|full) set -- -f "k8s/$PROFILE.yaml" ;;
 *) exit 2 ;;
esac
helm upgrade --install lab k8s --kube-context kind-inference -n lab "$@" \
 --set-string releaseId="${RELEASE_ID:-initial}" --set-string revision="${REVISION:-main}" \
 --set-string image="${IMAGE:-llm-serving-platform:phase1-cpu}" --set autoscale="${HPA:-false}" \
 --set-string kv="${KV_BYTES:-268435456}"
