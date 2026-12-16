"""Matched pairs of synthetic prompts against a local vLLM CPU pod."""
import argparse
import concurrent.futures
import csv
import re
import threading
import time
import urllib.request

from benchmarks.run import request


def metrics(url):
    with urllib.request.urlopen(url + "/metrics", timeout=10) as response:
        data = response.read().decode()
    capacity = int(re.search(r'kv_cache_size_tokens="(\d+)"', data)[1])
    preemptions = float(re.search(r'vllm:num_preemptions_total\{[^}]*\} (\S+)', data)[1])
    return capacity, preemptions


def measure(args, pool, words):
    barrier = threading.Barrier(2, timeout=15)
    prompt = "Read this list:" + " blue" * words + "\nCount from one to ten in English."

    def send():
        barrier.wait()
        return request(args, prompt)

    capacity, before = metrics(args.url)
    start = time.perf_counter()
    futures = [pool.submit(send) for _ in range(2)]
    rows = [f.result() for f in futures]
    duration = time.perf_counter() - start
    if any("error" in row for row in rows):
        raise RuntimeError(rows)
    _, after = metrics(args.url)
    if len({row["inputs"] for row in rows}) != 1 or after < before:
        raise ValueError("Unmatched pair or counter reset")
    return dict(cache_mib=args.mib, capacity_tokens=capacity, words=words,
                input_tokens_each=rows[0]["inputs"], output_tokens=sum(r["tokens"] for r in rows),
                pair_seconds=round(duration, 4), first_text_min_s=round(min(r["first_text"] for r in rows), 4),
                first_text_max_s=round(max(r["first_text"] for r in rows), 4),
                preemptions=int(after-before))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mib", type=int)
    parser.add_argument("csv")
    parser.add_argument("--url", default="http://127.0.0.1:18401")
    parser.set_defaults(limit=8, isolate_cache=True)
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(2) as pool, open(args.csv, "x", newline="") as out:
        measure(args, pool, 8)
        for i, words in enumerate([32, 640, 640, 32, 32, 640]):
            row = measure(args, pool, words)
            if i == 0:
                writer = csv.DictWriter(out, fieldnames=list(row), lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)
            out.flush()
            print(row, flush=True)


if __name__ == "__main__":
    main()
