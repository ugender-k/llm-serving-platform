"""Run beside the model on EC2. Emit one JSON record per completed level."""
import argparse
import concurrent.futures
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

from run import request, summarize

URL = "http://127.0.0.1:8000"
DATA_SHA = "47907d47d67085987a2393191ef66174edd66ccda739af80f71de3e0718d042f"


def host():
    ticks = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    mem = {line.split(":")[0]: int(line.split()[1]) for line in
           Path("/proc/meminfo").read_text().splitlines() if line.startswith(("MemTotal:", "MemAvailable:"))}
    return sum(ticks), sum(ticks[:3] + ticks[5:7]), (mem["MemTotal"]-mem["MemAvailable"])/1048576


def metrics():
    with urllib.request.urlopen(URL+"/metrics", timeout=10) as response:
        data = response.read().decode()
    keys = ["time_to_first_token_seconds", "request_time_per_output_token_seconds"]
    values = {}
    for key in [k+s for k in keys for s in ("_sum", "_count")] + ["prefix_cache_hits_total"]:
        samples = [float(line.split()[-1]) for line in data.splitlines()
                   if line.startswith("vllm:"+key+"{")]
        if not samples:
            raise ValueError("Missing server metric "+key)
        values[key] = sum(samples)
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mac", action="store_true", help="Run on macOS without Linux /proc sampling")
    opts = parser.parse_args()
    raw = Path("matched.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA:
        raise ValueError("Pilot dataset mismatch")
    prompts = [x["context"]+"\n"+x["question"] for x in json.loads(raw)]
    args = argparse.Namespace(url=URL, limit=16, isolate_cache=True)
    for c in (1, 2, 4):
        print(f"Measuring {len(prompts)} prompts at concurrency {c}",file=sys.stderr)
        warm = request(args, "Say hello.")
        if "error" in warm:
            raise RuntimeError(warm)
        # Allow vLLM to flush counters before taking the baseline.
        time.sleep(2)
        before = metrics()
        if not opts.mac:
            first = host()
            peak = first[2]
        with concurrent.futures.ThreadPoolExecutor(c) as pool:
            start = time.perf_counter()
            jobs = [pool.submit(request, args, p) for p in prompts]
            while True:
                _, pending = concurrent.futures.wait(jobs, timeout=1)
                if not opts.mac:
                    last = host()
                    peak = max(peak, last[2])
                if not pending:
                    break
            duration = time.perf_counter()-start
            rows = [j.result() for j in jobs]
        time.sleep(2)
        delta = {k:v-before[k] for k,v in metrics().items()}
        summary = summarize(rows, duration)
        if opts.mac:
            summary.update(cpu_pct=None, peak_used_gib=None)
        else:
            summary.update(cpu_pct=100*(last[1]-first[1])/(last[0]-first[0]), peak_used_gib=peak)
        for name,key in (("ttft_s","time_to_first_token_seconds"),("tpot_s","request_time_per_output_token_seconds")):
            count = delta[key+"_count"]
            summary[name] = delta[key+"_sum"]/count if count else None
        result = dict(config=dict(label="mac-vLLM" if opts.mac else "EC2", dataset_sha256=DATA_SHA, count=len(rows),
                                   limit=args.limit, repeat=False, isolate_cache=True),
                      concurrency=c, summary=summary, rows=rows, counters=delta)
        print(json.dumps(result),flush=True)
        if summary["error_rate"] or delta["prefix_cache_hits_total"] or delta["time_to_first_token_seconds_count"] != len(rows):
            raise RuntimeError("Failed requests, counter mismatch or shared cache hits. Inspect the raw run.")


if __name__ == "__main__":
    main()
