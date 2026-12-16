# Operator runbook

Use Docker Desktop with Kubernetes tools installed locally. If needed, install with `brew install kind kubectl helm uv`. The lab scripts target kind-inference and namespace lab. The cluster setup may change the current kubectl context.

## Deploy

Stop Compose first. Run `make cluster && make deploy`. Inspect startup with the following commands.

```sh
labctl() { kubectl --context kind-inference -n lab "$@"; }
labctl describe node
labctl get pvc,pods
labctl logs -f deployment/inference
labctl port-forward service/inference 8000:8000
```

In another terminal run `make smoke`. Port-forward must be restarted when its selected pod disappears. If the PVC is pending, check the default storage class. For an image failure, inspect the build architecture and reload the local image with make cluster.

## Monitoring and scaling

Start with `make metrics` for Prometheus, Grafana, Metrics Server and Argo Rollouts. Run `PROFILE=standard make deploy`, then wait for the Deployment with `labctl rollout status deployment/inference --timeout=20m`. Use `make kind-smoke` for a model check from inside the pod and `make metrics-check` for the scrape and dashboard queries. A histogram may return NaN without requests in its lookback window. Generate load before interpreting latency.

For optional logs and traces run `bash scripts/monitor.sh` and use `TRACING=true PROFILE=standard make deploy`. Keep TRACING=true on subsequent upgrades if using Tempo. It installs cluster-level controllers, CRDs and monitoring into the disposable kind cluster. Review chart versions with `helm --kube-context kind-inference list -n lab` and record them before experiments. Charts currently resolve from upstream repositories. Metrics Server skips kubelet TLS verification for this local cluster only.

Check that the node has headroom for another 5 GiB and two CPU cores. Run `PROFILE=standard HPA=true make deploy`. Confirm `labctl top pods` works. Inspect `labctl get hpa -w` during sustained traffic. A port-forward can trigger scale-up but cannot balance requests. For an in-cluster load source use the following from the repository root.

```sh
labctl create configmap load-client --from-file=benchmarks/locustfile.py --dry-run=client -o yaml | labctl apply -f -
labctl run load --image=locustio/locust:2.38.1 --restart=Never --rm -i --overrides='{"spec":{"volumes":[{"name":"code","configMap":{"name":"load-client"}}],"containers":[{"name":"load","image":"locustio/locust:2.38.1","volumeMounts":[{"name":"code","mountPath":"/code"}],"command":["locust","-f","/code/locustfile.py","--headless","-u","8","-r","2","-t","5m","--host","http://inference:8000"]}]}}'
```

Check whether CPU crosses 70%, a second replica becomes ready, and the replica count eventually falls. Model startup may outlast the burst. Treat unschedulable pods as a capacity failure.

Use `labctl port-forward svc/monitor-grafana 3000:80`. Retrieve the local admin password with `labctl get secret monitor-grafana -o jsonpath='{.data.admin-password}' | base64 -D`. Open localhost:3000. Check Qwen CPU inference, query Loki with `{pod=~"inference-.+"}`, and search Tempo after a request. Inspect endpoint names with `labctl get svc`. If OTLP imports fail, verify exporter packages in the image before enabling traces.

## Rollout

Switch from Deployment to Rollout by uninstalling the lab release first. This removes its cache claim and entails a new weight download. Do this only on the disposable lab. Keep monitoring installed.

```sh
helm --kube-context kind-inference -n lab uninstall lab
PROFILE=full make deploy
labctl get rollout,pods -w
# After Healthy, trigger a new template
PROFILE=full RELEASE_ID=trial2 KV_BYTES=335544320 make deploy
labctl get rollout,analysisrun,rs -w
```

For a published image set IMAGE to a pullable GHCR SHA tag. Use a new RELEASE_ID for every trial. Three successful candidate scrape checks permit promotion. Missing targets fail closed. Scrape health does not detect bad answers. Validate model output separately. An abort returns traffic to stable while desired state remains degraded. Restore the exact previous Helm values and verify Healthy. Inspect analysis runs and events before retrying.

For cleanup, `kind delete cluster --name inference` destroys all workloads and volumes in this dedicated cluster.

## Compact local setup

For Qwen plus monitoring, use 12 GiB of Docker memory if available. A 7.75 GiB node experienced severe memory pressure and control-plane timeouts during startup. Stop the Compose workload first. Keep the kind cluster and its cache across restarts.

```sh
make cluster
PROFILE=compact make metrics
PROFILE=compact make deploy
make kind-smoke
make metrics-check
```

The compact profile sets one active sequence, 1024 tokens, a 128 MiB KV pool and a fixed Qwen revision. After a successful first download, use `PROFILE=compact OFFLINE=true make deploy` to avoid Hub lookups. The served model name remains Qwen/Qwen2.5-1.5B-Instruct. Preserve both flags when updating the cached deployment. A fresh PVC must be populated before offline mode works.

The disposable CI cluster uses a Python HTTP fixture with 100 millicores requested and a 350 millicore limit. It exercises the same probes, HPA and rollout templates with a generated CPU load and failed scrape. It does not run inference. See [integration results](https://github.com/ugender-k/llm-serving-platform/actions/runs/49614242765) for the two-replica test.

Run `make kind-ui` to open loopback tunnels on 8000 and 3000 and the React playground on 5173. Stop any previous listeners first. Visit [the playground](http://127.0.0.1:5173/) and [the inference dashboard](http://127.0.0.1:3000/d/qwen-lab). Use admin and the password from the local Grafana secret described above. Run `make kind-load` to send three concurrent requests. A pod replacement closes its port-forward, so restart the helper after recovery.

### Candidate inference checks

For the full Argo profile, enable `--set inferenceGate=true` in the Helm
upgrade only when you can drive continuous traffic through the rollout.
The default gate checks scrape health. The additional gate samples one-minute
windows three times, starting after 30 seconds. It requires recent completions,
mean server latency at most 30 seconds (set `maxMeanLatencySeconds` to tune)
and no increase in vLLM engine errors. Missing metrics or idle candidates
fail closed. This does not detect incorrect text or upstream HTTP errors.
CI uses synthetic counters for good, slow and erroring candidates and a
separate HTTP 503 scrape failure. Inspect `kubectl --context kind-inference
-n lab get analysisruns` for the decision.
