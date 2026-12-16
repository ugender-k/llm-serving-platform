# Four clients on two CPU cores

On 16 December 2026, allowing four active sequences increased aggregate output
throughput by 35.4% and reduced median time to first text by 79.4%. The
trade-off was visible after streaming started. Median estimated time per
subsequent token rose from 0.287 to 1.782 seconds.

| Metric | One active sequence | Four active sequences |
|---|---:|---:|
| Successful requests | 200/200 | 200/200 |
| Wall time (s) | 1,225.51 | 905.27 |
| Generated tokens | 1,586 | 1,586 |
| Output tokens/s | 1.294 | 1.752 |
| First text P50 / P95 (s) | 22.27 / 27.97 | 4.58 / 11.44 |
| Response P50 / P95 / P99 (s) | 24.30 / 29.95 / 36.54 | 17.82 / 25.82 / 30.30 |
| Estimated time per output token P50 / P95 (s) | 0.287 / 0.318 | 1.782 / 2.564 |

For four simultaneous users asking short questions, four slots delivered
both earlier text and earlier completion. With one slot, an admitted request
streamed more smoothly while other users waited. Test longer generations
before choosing a setting for chat.

## Method

One local kind pod on an M5 Mac, vLLM CPU 0.31.0, two CPU cores, 7 GiB
container limit, 128 MiB KV cache and 1,024-token context. Qwen2.5-1.5B-Instruct
revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Four closed-loop
clients used the same ordered 200 SQuAD v2 prompts in each trial, unique
cache salts, temperature zero and at most eight output tokens. One warm-up
per trial was excluded. The pod was replaced between arms. Input token counts
matched by request index. Server output length does not establish answer quality.

Timing includes the local Kubernetes tunnel. First text is the first nonempty
streamed content. Estimated time per token divides the interval between first
and last text by output tokens minus one, excluding insufficient streams.
Percentiles use nearest rank. Each setting ran once, one slot first. Machine
load and order effects remain possible. P99 reflects just the third slowest
request. The eight-token cap emphasizes prompt processing.

[Request timings](../portfolio/scheduler.csv) · [Reproduce the study](benchmarking.md#isolate-the-scheduler-on-kind)
