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
