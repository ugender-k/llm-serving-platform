# Qwen inference lab

[Interactive results and recorded demo](https://ugender-k.github.io/llm-serving-platform/) · [On-demand AWS instructions](infrastructure/aws/README.md)

How much throughput can continuous batching buy before interactive latency suffers? This local Applied AI project compares Qwen2.5-1.5B-Instruct on a serial Transformers server and vLLM, then exercises rollout and recovery on a single-node kind cluster.

**Validation status** · The CPU server passed a live smoke test and streaming pilot. Main CI passed verification and image publication. Local kind served Qwen and recovered after pod deletion. A separate CI cluster tested autoscaling, canary promotion and rollback with a lightweight HTTP fixture. [Recovery evidence](docs/failure-analysis.md)

## What changed with four active sequences?

With four clients and a two-core CPU limit, raising the sequence limit from one to four improved output throughput by 35.4%. Median time to first text fell from 22.27 to 4.58 seconds, while subsequent tokens arrived more slowly. [400-request experiment and raw timings](docs/scheduler.md)

## Does a larger KV cache help?

At 682 input tokens per request, increasing cache capacity from 32 to 128 MiB reduced the median time to finish a pair by 5%. The first visible response often took longer. [Cache experiment and timings](docs/cache-context.md)

## CPU pilot

Native Transformers gave the lowest single-client latency among configurations that passed all three short-answer checks. Dynamic INT8 led on throughput but continued past two requested short answers. [Measurements and limitations](docs/cpu-pilot.md)

![CPU comparison](docs/cpu-pilot.png)

## Trace a request

[Follow a playground request through Loki, Tempo and Prometheus](docs/observability.md). Two live probes matched log entries to their OpenTelemetry spans, with about 80% of engine time spent processing the prompt.

## Local continuous delivery

[Deploy a verified main image by digest](docs/delivery.md). The local watcher checks GitHub Actions, upgrades the offline kind release and rolls back if Qwen fails an inference check.

## First run

Use an Apple Silicon Mac with Docker Desktop, Python, uv, Node 24 and Make. Start with four Docker CPUs and about 12 GiB of Docker memory on a 24 GB Mac. Check host memory pressure before adding workloads. The first startup requires internet access for images and model weights.

```sh
make check
make serve
make smoke
make ui
```

Open the local URL printed by Vite. The UI forwards streaming requests to the loopback server on port 8000. To stop the model, run `docker compose -f serving/docker-compose.yml down`. Omit volume deletion to preserve weights.

| Goal | Guide |
|---|---|
| Understand the architecture and resource profiles | [Design](docs/architecture.md) |
| Compare inference engines and generate plots | [Experiments](docs/benchmarking.md) |
| Deploy, monitor and recover | [Runbook](docs/runbook.md) |
| Investigate failures | [Failure analysis](docs/failure-analysis.md) |
| Review engineering decisions | [Decisions](docs/decisions.md) |

## Delivery

Pull requests run checks, frontend compilation, Helm validation and an image build. Main pushes also publish a SHA-tagged GHCR image. Local deployment is manually triggered. Once a full-profile update starts, Argo controls promotion and abort. No public runner has access to the Mac.

The project is local-only. There is no authentication or gateway. Keep ports on loopback. GPU profiling, cloud billing and public serving are outside this CPU experiment.
