set -eu
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
helm repo add grafana https://grafana.github.io/helm-charts --force-update
helm repo add argo https://argoproj.github.io/argo-helm --force-update
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/ --force-update
helm repo update
install_chart() {
  helm upgrade --install --kube-context kind-inference -n lab --wait --timeout 12m "$@"
}
install_chart metrics metrics-server/metrics-server --set 'args[0]=--kubelet-insecure-tls'
install_chart rollouts argo/argo-rollouts --set controller.replicas=1
install_chart tempo grafana/tempo --set fullnameOverride=tempo
install_chart loki grafana/loki -f observability/loki.yaml
install_chart collector grafana/alloy -f observability/alloy.yaml
install_chart monitor prometheus-community/kube-prometheus-stack -f observability/monitor.yaml
