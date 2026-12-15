# Request and release paths

```mermaid
flowchart TD
  UI[React / Vite] --> API[Loopback port 8000]
  Client[Streaming benchmark] --> API
  Client --> Reference[Transformers on 8001]
  API --> Local[Compose vLLM]
  API --> Forward[kubectl port-forward]
  Forward --> Service[Inference service]
  Service --> Stable[Stable pod]
  Service --> Candidate[Candidate pod]
  Prom[Prometheus] --> Stable
  Prom --> Candidate
  Argo[Argo Rollouts] --> Prom
  Argo --> Candidate
  Grafana --> Prom
  Grafana --> Loki
  Grafana --> Tempo
```

Choose one port 8000 path at a time. Kubernetes port-forward picks a pod and stays attached to it. For traffic distribution, use independent connections to the ClusterIP from inside the cluster. The full rollout approximates 50% with one ready pod per revision. No weighted ingress is installed. The first rollout establishes stable without analysis.

| Profile | Workload | Purpose |
|---|---|---|
| lite | One Deployment replica | Health and inference |
| standard | Deployment plus telemetry, optional HPA | Queue, latency, scaling |
| full | Two Rollout replicas, telemetry | Promotion and abort |

Two replicas request 10 GiB and four CPUs before Kubernetes and monitoring. Check node allocatable resources and existing requests first. Memory limits total 14 GiB for models alone. Prefer lite if headroom is small. A ReadWriteOnce cache is shared on one node. Multi-node deployment needs a new cache strategy.

The Helm chart is scoped to a single lab release. A GPU profile would require compatible runtime images, scheduling resources and fresh measurements. A future gateway could enforce identity, quotas and admission control.
