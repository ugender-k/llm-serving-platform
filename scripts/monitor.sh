#!/usr/bin/env bash
set -euo pipefail
bash scripts/metrics.sh
helm repo add grafana https://grafana.github.io/helm-charts --force-update
install_chart() {
  helm upgrade --install --kube-context kind-inference -n lab --wait --timeout 12m "$@"
}
install_chart tempo grafana/tempo --set fullnameOverride=tempo
install_chart loki grafana/loki -f observability/loki.yaml
install_chart collector grafana/alloy -f observability/alloy.yaml
install_chart monitor prometheus-community/kube-prometheus-stack --version 96.2.2 -f observability/monitor.yaml -f observability/sources.yaml
