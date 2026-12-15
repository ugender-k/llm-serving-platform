"""Validate matched EC2 runs and report Linux On-Demand compute equivalents."""
import csv
import hashlib
import json
import sys
from pathlib import Path

from cloud import DATA_SHA

RATE = 0.1008
FIELDS = ["clients","mac_tok_s","ec2_tok_s","ec2_median_s","ec2_p95_s",
          "mean_ttft_s","mean_tpot_s","cpu_pct","peak_used_gib","usd_per_million"]


def compute_cost(rate, throughput):
    if throughput <= 0 or rate < 0:
        raise ValueError("Invalid cost inputs")
    return rate * 1_000_000 / (3600 * throughput)


def baseline():
    if hashlib.sha256(Path("runs/matched.json").read_bytes()).hexdigest() != DATA_SHA:
        raise ValueError("Unexpected prompt file")
    return {int(r["clients"]):r for r in csv.DictReader(Path("docs/cpu-pilot.csv").read_text().splitlines())
            if r["engine"] == "vLLM"}


def build(raw, mac):
    if [x["concurrency"] for x in raw] != [1,2,4]:
        raise ValueError("Expected exactly three complete measurements")
    for record in raw:
        c = record["concurrency"]
        cfg, s, rows, counters = (record[k] for k in ("config","summary","rows","counters"))
        if (cfg["label"] != "EC2" or cfg["dataset_sha256"] != DATA_SHA or cfg["limit"] != 16 or not cfg["isolate_cache"]
                or cfg["repeat"] or s["error_rate"] or len(rows) != 12
                or sum(r["inputs"] for r in rows) != int(mac[c]["prompt_tokens"])
                or counters["prefix_cache_hits_total"] or counters["time_to_first_token_seconds_count"] != 12):
            raise ValueError("Unmatched sample or contaminated server metrics")
        speed = sum(r["tokens"] for r in rows)/s["seconds"]
        yield [c, float(mac[c]["output_per_s"]), speed, s["latency"]["p50"],s["latency"]["p95"],
               s["ttft_s"],s["tpot_s"],s["cpu_pct"],s["peak_used_gib"],compute_cost(RATE,speed)]


if __name__ == "__main__":
    mac = baseline()
    if sys.argv[1] == "--check":
        assert sorted(mac) == [1,2,4]
        sys.exit(0)
    out = Path(sys.argv[1])
    raw = [json.loads(line) for line in (out/"raw.jsonl").read_text().splitlines()]
    rows = list(build(raw,mac))
    with (out/"comparison.csv").open("w",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(FIELDS)
        writer.writerows([[round(v,4) if v is not None else "" for v in row] for row in rows])
    print((out/"comparison.csv").read_text())
    print("Compute-only estimate at $0.1008/hour under sustained load. Excludes idle time, storage, networking and credits.")
