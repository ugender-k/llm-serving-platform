#!/usr/bin/env bash
# Extend existing lab monitoring without changing its compact/full profile.
set -euo pipefail
cd "$(dirname "$0")/.."
lab_helm() { helm --kube-context kind-inference -n lab "$@"; }
if ! lab_helm status monitor >/dev/null 2>&1; then
  PROFILE="${PROFILE:-compact}" bash scripts/metrics.sh
else
  helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
fi
helm repo add grafana https://grafana.github.io/helm-charts --force-update
install_chart() {
  lab_helm upgrade --install "$1" "grafana/$2" --version "$3" \
    -f "observability/$2.yaml" --wait --timeout 8m
}
install_chart tempo tempo 1.24.4
install_chart loki loki 7.7.0
install_chart collector alloy 1.17.0
lab_helm upgrade monitor prometheus-community/kube-prometheus-stack \
  --version 96.2.2 --reuse-values -f observability/sources.yaml --wait --timeout 8m
