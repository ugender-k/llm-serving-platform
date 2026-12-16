# How cache capacity affects two simultaneous requests

For 682-token inputs, increasing the KV cache from 32 to 128 MiB reduced
median time to complete both requests by 5.0%. The first visible text
for either client took over 28 seconds in four of six larger-cache pairs. With 74-token inputs,
the 0.07-second difference was small relative to run-to-run variation.

| Input tokens each | Cache MiB | Pair completion median (range), s | Earlier first text median, s | Later first text median, s |
|---:|---:|---:|---:|---:|
| 74 | 32 | 6.108 (5.575–6.298) | 2.012 | 4.016 |
| 74 | 128 | 6.034 (5.822–6.365) | 2.023 | 4.022 |
| 682 | 32 | 33.145 (32.986–33.732) | 14.515 | 31.028 |
| 682 | 128 | 31.475 (30.676–32.060) | 28.651 | 29.240 |

First-text columns summarize the minimum and maximum within each pair.
With the larger cache, four long pairs produced first text within 10 ms
of each other, while the other two showed a gap over 14 seconds.
The smaller cache consistently let one client see text around 14.5 seconds
and the other around 31 seconds. The server reported zero preemptions in
all measured pairs. Waiting before admission can occur without preemption.

## Why the longer inputs matter

vLLM reported 1,152 and 4,608 token slots respectively, in 128-token blocks.
Each long request requires six blocks including its eight output tokens.
Both requests together need twelve blocks. The smaller cache has nine,
the larger has 36. Short requests fit either way. Extra capacity lets the
server admit more work together, while two CPU cores still share that work.
Client timings alone cannot identify exactly how the scheduler batched tokens.

## Method and limits

Local Apple M5, kind, one Qwen2.5-1.5B-Instruct pod, vLLM CPU 0.31.0,
two CPU cores, 7 GiB memory limit, two sequence slots and a fixed 1,024-token
context limit. The experiment varied actual prompt length. Each pass ran
three pairs per input length per cache size. Trial 1 used 32 then 128 MiB.
Trial 2 reversed the order. One warm-up pair per pod was excluded.
All 48 measured requests returned eight output tokens each. Unique salts
prevented cross-request prefix reuse. Pair time includes the local tunnel.
These synthetic counting prompts test serving latency. Six pairs per
condition are insufficient for reliable tail estimates or general chat claims.

[Download all 24 pairs](../portfolio/cache-context.csv) · [Run both passes](benchmarking.md#cache-capacity-and-prompt-length)
