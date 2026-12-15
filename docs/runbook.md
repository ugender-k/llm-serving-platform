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

Run `bash scripts/monitor.sh` once. It installs cluster-level controllers, CRDs and monitoring into the disposable kind cluster. Review chart versions with `helm --kube-context kind-inference list -n lab` and record them before experiments. Charts currently resolve from upstream repositories. Metrics Server skips kubelet TLS verification for this local cluster only.

Run `PROFILE=standard HPA=true make deploy`. Confirm `labctl top pods` works. Inspect `labctl get hpa -w` during sustained traffic. A port-forward can trigger scale-up but cannot balance requests. For an in-cluster load source use the following from the repository root.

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
