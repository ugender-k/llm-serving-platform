# Qwen2.5-1.5B-Instruct on an Apple M5

For a single-user demo, start with native Transformers. Median response time was 2.95 s and it passed all three short-answer checks. Dynamic INT8 was faster at 2.15 s but sometimes continued generating unwanted text.

![CPU comparison](cpu-pilot.png)

[All nine measurements](cpu-pilot.csv)

## Load and output quality

- vLLM rose from 2.689 to 4.632 generated tokens/s between one and four clients. Median latency rose from 5.61 to 13.10 s. There were zero cross-request prefix hits.
- Native Transformers serialized generation. Throughput changed from 5.110 to 4.905 tokens/s while median latency increased from 2.95 to 11.93 s.
- Dynamic INT8 delivered 7.38–7.48 tokens/s. Every output reached 16 tokens. PyTorch warned that QNNPACK ignores reduce_range. The experiment does not establish why the outputs differed.

Run python3 benchmarks/quality.py against port 8000 or add --url http://127.0.0.1:8001 for each reference server. Both standard servers passed all three prompts. INT8 returned Tuesday correctly but continued after Paris with an unrelated article prompt and after 19 with an explanation. These checks measure format compliance on three examples only.

Separately, eight repeated requests at concurrency one gave median latency of 5.605 s with isolated prefixes and 3.710 s with sharing. Server counters including warm-up showed 0/1160 and 896/1160 cached tokens. This was a fixed-order comparison on one prompt during a background download.

## Reproduction and limits

Follow the [short comparison protocol](benchmarking.md#short-comparison-with-controlled-prefix-reuse). Supply three raw run directories to benchmarks/compare.py with --out docs/cpu-pilot. The script checks dataset hashes, prompt token counts, output caps and concurrency levels.

- December 15, 2026. Apple M5, 24 GB. Docker Linux ARM64 vLLM 0.31.0, 256 MiB KV allocation, 2048-token context. Native macOS PyTorch 2.8.0 and Transformers 4.55.4, four threads, BF16 weights or dynamic QNNPACK INT8 linear layers.
- Reference revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306. Weight SHA-256 verified. vLLM identified the same model but its revision was unavailable. BF16 used single unpadded sequences with an inferred attention mask, made explicit for subsequent runs.
- Dataset SHA-256 47907d47d67085987a2393191ef66174edd66ccda739af80f71de3e0718d042f. Each point used 12 distinct prompts totaling 1918 input tokens, greedy decoding, a 16-token cap and one excluded warm-up. All 108 requests completed. Generated totals per point were 182, 183 and 192 tokens respectively.
- One trial per point. P95 is the slowest of 12 requests. Native and container scheduling differ. An earlier vLLM trial during setup produced 2.295, 3.493 and 4.584 tokens/s. The chart uses the repeat after downloads finished. This comparison does not isolate a batching effect or predict GPU performance.
