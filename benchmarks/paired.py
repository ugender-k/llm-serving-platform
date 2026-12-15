"""Combine two instrumented vLLM repeats without exposing prompts or machine IDs."""
import argparse
import csv
import json
from pathlib import Path

from cloud_report import baseline, build


def paired(local, remote):
    if [r["concurrency"] for r in local] != [1, 2, 4]:
        raise ValueError("Incomplete Mac trial")
    validated = list(build(remote, baseline()))
    for mac, ec2, costs in zip(local, remote, validated):
        for k in ("dataset_sha256","count","limit","repeat","isolate_cache"):
            if mac["config"][k] != ec2["config"][k]:
                raise ValueError(f"Different setting: {k}")
        if [r["inputs"] for r in mac["rows"]] != [r["inputs"] for r in ec2["rows"]]:
            raise ValueError("Unmatched input tokens")
        for target, run in (("Mac M5",mac), ("EC2 Mumbai",ec2)):
            s, counters = run["summary"], run["counters"]
            if (s["error_rate"] or counters["prefix_cache_hits_total"] or
                    counters["time_to_first_token_seconds_count"] != 12 or
                    counters["request_time_per_output_token_seconds_count"] != 12):
                raise ValueError("Mismatched counter or failed request")
            tokens = sum(row["tokens"] for row in run["rows"])
            yield dict(platform=target, clients=run["concurrency"], requests=len(run["rows"]),
                       input_tokens=sum(row["inputs"] for row in run["rows"]), output_tokens=tokens,
                       seconds=round(s["seconds"],3), tokens_s=round(tokens/s["seconds"],3),
                       mean_ttft_s=round(s["ttft_s"],3), mean_tpot_ms=round(1000*s["tpot_s"],1),
                       median_s=round(s["latency"]["p50"],3), p95_s=round(s["latency"]["p95"],3),
                       cpu_pct=round(s["cpu_pct"],1) if run is ec2 else "",
                       peak_used_gib=round(s["peak_used_gib"],2) if run is ec2 else "",
                       compute_usd_per_million=round(costs[-1],2) if run is ec2 else "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mac",type=Path)
    parser.add_argument("ec2",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    rows = list(paired(*[[json.loads(x) for x in p.read_text().splitlines()] for p in (args.mac,args.ec2)]))
    with args.output.open("w",newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
