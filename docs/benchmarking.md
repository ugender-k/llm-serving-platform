# Experiment protocol and results

No live measurements are available yet. Treat all settings as hypotheses.

1. Export REVISION as the same immutable Hugging Face model commit for both engines. Run `make prompts` once. The fetcher takes the first answerable SQuAD v2 examples, so contexts repeat. Record the dataset checksum and avoid generalizing beyond this workload.
2. Stop unrelated workloads. Run `COUNT=8 bash scripts/experiments.sh` for a pilot. Repeat with COUNT=200 or more for tail analysis. The script rebuilds and restarts the lab service, runs a smoke test, and saves raw measurements and Prometheus snapshots. Allow recovery between trials. Repeat at least three times and rotate order to assess thermal effects.
3. With Compose stopped, run `make baseline`. In a second terminal run `python3 benchmarks/run.py transformers --url http://127.0.0.1:8001 --count 200`. Stop with Ctrl-C. Repeat with `INT8=1 make baseline` and label transformers-int8 if the CPU supports dynamic quantization. Record unsupported kernels as failures. Compare sample answers before drawing quality conclusions.
4. Select matched trial directories. Run `uv run --python 3.11 --extra plots python benchmarks/report.py --plots runs/default-* runs/transformers-* > runs/report.md`. Inspect runs/comparison.png, per-request JSON and error rates. Archive the session file, image digest, OS, dtype and uv lock with each trial.

| Comparison | Independent variable | Evidence |
|---|---|---|
| default vs serial | Four vs one active sequence | Output tokens/s, waiting requests, first text P95 |
| default vs larger | 256 vs 512 MiB KV | Cache fraction, preemptions, latency |
| prefixOff vs prefixOn | Same repeated prompt | Prefix hits, prompt latency |
| default vs Transformers | Linux container vs native macOS CPU stack | End-to-end service performance |
| Transformers vs INT8 | Dynamic linear weights | Memory, throughput and response changes |

One warm-up precedes each closed-loop concurrency level. Earlier levels can prime later caches. Use separate cold starts and one --levels value per run to isolate cold-cache effects. Both clients request greedy decoding with a 64-token cap. EOS can shorten output. Compare actual token counts. Four Torch threads and a Docker four-CPU quota do not guarantee equivalent scheduling. This is a system comparison, with virtualization and tokenization overhead included.

Successful completions and generated tokens are divided by total wall time including failures. Percentiles use nearest rank on successful requests. First visible text approximates TTFT. Chunk gaps are not token intervals. Estimated TPOT divides first-to-last text time by generated tokens minus one. Transformers buffers words. Use server histograms for vLLM TTFT and ITL after checking metric names in /metrics. Never pool P95s as raw samples.

Report the highest throughput meeting a predeclared latency target and error budget. If none qualify, say so. Local cloud spend is zero. Energy cost per million tokens requires measured incremental kWh multiplied by the electricity tariff and 1,000,000 divided by generated tokens. Without a meter, leave it unreported.

## Short comparison with controlled prefix reuse

Use the same 200-row source file from make prompts. The selector takes the first 12 distinct contexts between 351 and 649 characters. Run each server alone on the measurement path. Keep the same model revision and four CPU threads. Use the same Python interpreter for the client across runs.

```sh
python3 benchmarks/select_prompts.py data/squad_prompts.json runs/matched.json
python3 benchmarks/run.py vllmCold --isolate-cache --dataset runs/matched.json --count 12 --levels 1 2 4 --limit 16
bash scripts/cache-pilot.sh
# Start make baseline in another terminal after the vLLM tests finish
python3 benchmarks/run.py transformers --url http://127.0.0.1:8001 --dataset runs/matched.json --count 12 --levels 1 2 4 --limit 16
```

The optional MODEL_PATH environment variable points to an already-verified local model directory. To test dynamic INT8, stop the baseline and restart it with INT8=1. Verify that the same input token counts were processed. Report any differences in output counts. The run JSON includes a SHA-256 checksum of the input file.

The isolation flag assigns each request a fresh vLLM cache salt. Confirm the prefix hit counter stays flat. This prevents reuse between requests while leaving caching enabled. The cache pilot sends the same question eight times per condition at concurrency one, isolated first and shared second. Server counters include a short warm-up request per condition. Keep all other clients idle. This measures reuse with the same cache allocation. Changing cache capacity or max active sequences still requires a server restart.

## On-demand EC2 benchmark

From the repository root, use the same prompt file as the M5 pilot. If missing, run make prompts and then the selector above. The benchmark checks its SHA-256 before starting any compute. The first SSH connection must already have been verified with the verify command.

```sh
bash scripts/aws-demo.sh benchmark
```

Use this only for the dedicated demo. It stops the instance on normal exit and handled failures, even if the instance was already running. If your terminal closes unexpectedly, verify the state with the status command. The two-hour VM timer provides an independent fallback.

The command transfers only the runner, its Python helper and the 12 prompts to a temporary directory. The client runs beside vLLM on EC2. The Mac receives JSON samples over SSH, excluding network latency between the Mac and Mumbai from the timings. Each concurrency level gets one warm-up and 12 greedy requests capped at 16 output tokens. Each request has a fresh cache salt. Keep the model idle outside the test.

Artifacts live in runs/ec2-*/. The raw.jsonl file contains per-request timings and aggregate counters. The comparison.csv file includes output throughput, end-to-end latency and server-side timing. To retry only reporting, use python3 benchmarks/cloud_report.py with the exact result directory as its argument.

- Mean TTFT and mean per-request TPOT use differences in vLLM histogram sums divided by observation counts. The client also records first visible text and chunk gaps separately.
- Host CPU utilization uses the change in non-idle user, nice, system, IRQ and soft IRQ ticks divided by total ticks including steal and I/O wait. Peak host memory is the largest sample of total minus available memory at roughly one-second intervals. Both include the load client and OS.
- The compute-only USD per million generated tokens estimate uses 0.1008 USD per hour for Linux On-Demand m7i-flex.large in Mumbai, divided by 3600 and observed output tokens per second, multiplied by one million. Check the current regional rate before reuse. This excludes startup, idle periods, IPv4, EBS, transfer, taxes and credits. It is not an invoice.
- The EC2 service admits one sequence at a time, with two vCPUs and a 128 MiB KV pool. The Mac has a four-CPU Docker quota, four active sequences and 256 MiB KV. More EC2 clients can add queue delay even when only one sequence is active. Compare these as deployed systems. P95 is the slowest request at this sample size.

For a separate Mac timing repeat, keep only the local vLLM service active on port 8000 and run the following from the repository root. Linux host metrics are intentionally omitted.

```sh
mkdir -p runs/mac-metrics
cp runs/matched.json runs/mac-metrics/
(cd runs/mac-metrics && python3 ../../benchmarks/cloud.py --mac > raw.jsonl)
```

### Matched Mac and EC2 repeat

Use `python3 benchmarks/paired.py runs/mac-metrics/raw.jsonl runs/ec2-EXAMPLE/raw.jsonl portfolio/cloud-comparison.csv` with the actual EC2 folder. This pairs fresh instrumented runs. The one-command EC2 report uses the original CPU pilot Mac column for historical context. Use the paired export for the measured server timings.

[Paired results](../portfolio/cloud-comparison.csv) cover 72 requests with no errors. All six groups consumed 1,918 input tokens and generated 182 output tokens each. At concurrency one, EC2 started sooner (1.10 vs 2.68 seconds mean TTFT), but needed 506 ms per output token against 221 ms on the Mac. At four clients, EC2 served 1.79 tokens/s and the Mac served 4.75. The EC2 host was near full CPU utilization with a one-sequence scheduling limit. These data do not establish which limit dominates. Use one client for the cloud demo. A follow-up trial should vary the sequence limit while holding CPU quota and the prompts fixed.

## Isolate the scheduler on kind

Start with an idle offline compact release in the lab namespace, with weights
already cached. Run `bash scripts/scheduler-study.sh`. The script changes the
single deployment temporarily, so expect a service interruption and reconnect
any existing port forwards afterwards. Avoid concurrent Helm changes. It saves
the original release revision and rolls back on exit. If interrupted by a host
restart, inspect `helm --kube-context kind-inference -n lab history lab` and
roll back to the pre-study revision.

Each arm warms up once, then sends the same 200 SQuAD questions through four
closed-loop clients with an eight-token cap and distinct cache salts. Only
the active sequence limit changes from one to four. Read the per-request
JSON and report under `runs/scheduler-*/`. First text measures client-observed
time including forwarding and queueing. The short outputs emphasize prefill.
Compare output token counts alongside throughput, and repeat in reverse order
before generalizing from a single pass. P99 is the third slowest of 200
successful requests using the nearest-rank estimator.

## Cache capacity and prompt length

On an idle offline compact lab, run `bash scripts/cache-context.sh` from
the repository root. This replaces the single local inference pod twice,
interrupts existing tunnels and restores the prior Helm revision on exit.
Do not deploy other changes during the experiment. If the host restarts,
check the release history and restore the pre-experiment revision using
`helm --kube-context kind-inference -n lab rollback lab REVISION --wait`.
Restart local tunnels after the experiment.

Each cache size uses two active slots, a 1,024-token model limit and two
concurrent clients. A barrier releases the requests together. Each sends
the same synthetic list followed by a counting instruction with a unique
cache salt. The server reports input length including the chat template.
The runner excludes one warm-up pair per pod and alternates which size
comes first in each of three blocks. It records pair completion time,
the earlier and later first text, and the change in the engine preemption
counter. Read the two CSV files in the printed runs directory. With three
pairs per cell report medians and ranges, avoiding tail percentile claims.

Repeat with `bash scripts/cache-context.sh reverse` to run 128 MiB before
32 MiB. Combine both passes by cache size and input token count. Keep each
pair together when aggregating. The earlier and later first-text times are
the minimum and maximum within a pair, not fixed client identities.
