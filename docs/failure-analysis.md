# Failure log and drill checklist

The original ARM64 worker reported 0.61 GiB free at KV allocation and requested 4 GiB. The old Dockerfile comment did not enforce a cache size. Compose now supplies 268435456 bytes, pins the base runtime and avoids a second vLLM installation. This addresses the recorded allocation mismatch. The local Compose and kind inference smoke checks passed.

| Drill | Procedure | Pass evidence |
|---|---|---|
| Pod loss | Run bash scripts/failure.sh crash on lite | New pod UID, ready status and smoke response |
| Traffic spike | Run the standard load client | Capture queue, latency, errors and replica timeline |
| Stalled candidate | Run bash scripts/failure.sh rollback on healthy full | Abort flag, original stable hash, ready pods and successful prompt |
| Missing telemetry | Inspect failed analysis on missing candidate series | Analysis fails without promotion |
| Resource pressure | Inspect events and previous container logs after an allocation failure | Distinguish allocation error from OOMKilled and FailedScheduling |

The rollback drill deliberately replaces the candidate command with a failing process. Reapply the last healthy release settings after the drill. Do not exhaust host memory to simulate an OOM. Record timestamps, observed results and recovery time in each trial. The CI rollback used a failed metrics scrape. The separate stalled-start drill remains unverified.

## December 16, 2026 · Local kind

Docker Desktop initially exposed 7.75 GiB. The control plane timed out under memory pressure, and a model restart logged a DNS lookup failure. With 14 GB allocated, the pinned 2.88 GiB checkpoint loaded from the persistent volume in offline mode. The compact profile served one sequence at a time.

Three simultaneous requests returned HTTP 200 with 48 generated tokens each after 15.27, 30.36 and 45.27 seconds. Prometheus sampled one active and two waiting at the peak. [Queue samples](../portfolio/kind-queue.csv) are ten seconds apart. Grafana loaded the six-panel Qwen CPU inference dashboard.

After deleting the only serving pod, the new pod had a different UID, reached Ready in 31 seconds and answered Paris 33 seconds after the drill began. This was one cached recovery with downtime. The React development proxy also streamed a complete response after reconnecting.

## Separate CI exercise

[Main integration run](https://github.com/ugender-k/llm-serving-platform/actions/runs/49614242765) used an HTTP test fixture. HPA reached two ready pods. A healthy revision passed the Prometheus gate, then a revision returning HTTP 503 on /metrics failed analysis. Both replicas returned to the stable revision. Two live Qwen replicas were not tested.

## Isolated startup and memory failures

[CI run 49697439436](https://github.com/ugender-k/llm-serving-platform/actions/runs/49697439436)
verified two failures in a disposable kind cluster. The test inspected the
container termination reason and exit code before redeploying the healthy
fixture and waiting for the Deployment to become available.

| Injection | Observed termination | Recovery |
|---|---|---|
| Exit before binding the HTTP port | Error, 42 | Healthy fixture redeployed |
| Allocate 180 MiB inside a 128 MiB container | OOMKilled, 137 | Healthy fixture redeployed |

These checks exercise Kubernetes with a small Python server. They do not
establish a minimum memory allocation for Qwen. Recovery in these two tests
is scripted. Separately, Argo automatically returned to both stable replicas
when the candidate scrape failed, its synthetic mean latency reached 90
seconds, or its synthetic engine error count increased.
