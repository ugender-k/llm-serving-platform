# Follow one Qwen request

The local playground displays a trace ID when tracing is enabled. Vite forwards
a W3C traceparent header and a matching request ID to vLLM. The engine exports
an OpenTelemetry span directly to Tempo over OTLP gRPC. Alloy watches inference
pod logs in the lab namespace and forwards them to Loki. Prometheus provides
aggregate context for the same pod. Request IDs stay out of metric labels.

## Enable on an existing compact lab

The tested setup uses a 14 GiB Docker Desktop allocation, a cached model and
a single replica. The Helm upgrade replaces the pod. Stop existing lab tunnels
before starting the new ones. Run from the repository root.

```sh
bash scripts/monitor.sh
helm --kube-context kind-inference -n lab upgrade lab k8s --reuse-values --set tracing=true --wait --timeout 5m
bash scripts/kind-ui.sh
```

Keep the last command running. For subsequent deploys keep TRACING=true and
preserve the same profile, image and offline settings. In another terminal run
`python3 scripts/observe.py`. This sends a short real request through Vite.
It waits for the same request in Loki and Tempo and checks the completion
counter increased. Run on an idle lab since that counter includes other users.

1. Open [the playground](http://127.0.0.1:5173) and run a prompt. Copy the trace ID.
2. In [Grafana Explore](http://127.0.0.1:3000/explore), choose Loki and replace
   TRACE_ID in `{pod=~"inference-.+"} |= "otel-TRACE_ID"`. Allow time for export.
3. Expand a matching log line and follow TraceID to Tempo, or paste the
   hexadecimal ID in Tempo. Inspect the llm_request span and its gen_ai.latency
   fields. The client propagates context without exporting a separate browser span.
4. Check the Qwen CPU inference dashboard for queue depth and cache usage.
   The [runbook](runbook.md) covers local Grafana credentials.

## Measured on 16 December 2026

| Engine timing | Request A | Request B |
|---|---:|---:|
| Queue | 0.17 ms | 0.02 ms |
| Prefill | 1,512.82 ms | 1,375.79 ms |
| Decode | 372.36 ms | 354.83 ms |
| End to end | 1,896.11 ms | 1,738.57 ms |

Each check found its own log and trace and observed one additional completion.
Prefill dominated these two short requests. The span includes overhead outside
the listed phases and excludes the browser round trip. These are diagnostic
examples, not a latency benchmark.

## Operating limits

This configuration is for a trusted local cluster. Keep services internal.
The Alloy role can read pod logs in lab and its discovery filter selects
inference. INFO request logging includes IDs and sampling parameters. Avoid
sensitive prompts and debug logging. Loki uses a 2 GiB temporary volume.
Tempo uses ephemeral storage with two-hour retention. Pod replacement can
erase history. The pinned Tempo chart is deprecated upstream. Re-evaluate
the deployment method before production use.

If no logs appear, check `kubectl --context kind-inference -n lab logs deploy/collector-alloy`
and Loki readiness. If traces are missing, check that the deployment has
the OTLP endpoint and restart the UI after enabling tracing. To stop exporting,
repeat the Helm command with tracing=false and restart the tunnels. This
keeps the collectors and Grafana sources installed.
