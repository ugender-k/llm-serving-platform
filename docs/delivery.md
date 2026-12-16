# Local continuous delivery

GitHub Actions builds the multi-platform serving image on main. A foreground
process on the Mac pulls eligible releases into the existing offline
single-replica lab. The cluster credentials stay local. GitHub receives no
kubeconfig and no public runner executes workflows on the Mac.

## Run

Use a trusted checkout with the cached model, Helm 3 or 4, kubectl,
Python 3 and an authenticated GitHub CLI with read access to Actions logs.
The context is fixed to kind-inference, namespace lab, release lab. The
repository is fixed to ugender-k/llm-serving-platform.

| Command | Effect |
|---|---|
| `make cd-plan` | Inspect the main release without updating Helm |
| `make cd-once` | Check and deploy an eligible new image once |
| `make cd-watch` | Check every 120 seconds while this process runs |

Stop the watcher between deployments with Ctrl+C before benchmarks or
manual upgrades. There is no background startup service. Avoid interrupting
an upgrade. A local file lock prevents overlapping delivery processes in
the same checkout. Keep the checkout unchanged while watching. The watcher
uses the local chart and smoke test, never checks out new code, and only
automates the serving image and release ID. Review chart and client changes
separately. Each new main SHA can restart the pod, including documentation
merges. Allow for downtime on this single-replica profile.

## Decision and recovery

1. Resolve the main SHA. Skip a matching release ID with a pinned registry image.
2. Require a successful main push of the platform workflow for that SHA.
   If a Kubernetes integration run exists for it, require success too.
3. Read the successful publish job's BuildKit output. Require one distinct
   manifest digest for the exact repository and SHA tag. Expired logs or
   changed output format stop the run. No floating-tag fallback is used.
4. Recheck main and the Helm revision. Upgrade with the digest while
   preserving the existing values. Helm handles readiness failures.
5. Ask Qwen the capital of France. A failed application check triggers
   rollback to the previous revision and a second real inference check.
   A competing release change blocks that rollback.

A pending or failed CI run is skipped. A command error or failed rollout
stops the watcher for inspection. Check `helm --kube-context kind-inference
-n lab history lab` and the pod logs before restarting it. If a bad build
is still at the tip, wait for a fix to avoid retrying it. Run
`python3 scripts/observe.py` with the traced playground running to verify
telemetry after a rollout. Requests in flight can fail during replacement.

## Local verification

The [main publication](https://github.com/ugender-k/llm-serving-platform/actions/runs/49715797778)
for commit b551578 passed alongside the
[integration checks](https://github.com/ugender-k/llm-serving-platform/actions/runs/49715797859).
Helm revision 13 deployed its image and Qwen returned Paris. A second check
skipped the unchanged release. For a controlled drill, revision 14 used
the same image with a different release ID and an injected failed smoke
check. Revision 15 restored revision 13's values. Qwen returned Paris again,
the service tunnels reconnected, and the telemetry probe matched the
request in Loki and Tempo. This tests the rollback path without introducing
a deliberately broken model image.
