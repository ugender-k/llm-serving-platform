#!/usr/bin/env bash
set -euo pipefail
install_lab_chart() {
  helm upgrade --install --kube-context kind-inference -n lab --wait --timeout 10m "$@"
}
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ --force-update
helm repo add argo https://argoproj.github.io/argo-helm --force-update
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
install_lab_chart metrics metrics-server/metrics-server --version 3.14.0 --set 'args[0]=--kubelet-insecure-tls'
install_lab_chart rollouts argo/argo-rollouts --version 2.44.1 --set controller.replicas=1
if [[ "${PROFILE:-}" == compact ]]; then
  set -- -f observability/compact.yaml
else
  set --
fi
if helm --kube-context kind-inference -n lab status collector >/dev/null 2>&1; then
  set -- "$@" -f observability/sources.yaml
fi
install_lab_chart monitor prometheus-community/kube-prometheus-stack --version 96.2.2 -f observability/monitor.yaml "$@"
