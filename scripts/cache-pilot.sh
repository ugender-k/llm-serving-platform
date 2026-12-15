#!/usr/bin/env bash
# Compare the same repeated prompt with and without cross-request prefix reuse.
set -euo pipefail
input=${1:-runs/matched.json}
out="runs/prefix-$(date +%s)"
mkdir -p "$out"
metrics() { curl -fsS http://127.0.0.1:8000/metrics > "$out/$1.prom"; }
metrics before
for mode in isolated shared; do
  set --
  if [ "$mode" = isolated ]; then set -- --isolate-cache; fi
  python3 benchmarks/run.py "prefix-$mode" --dataset "$input" --count 8 --levels 1 --limit 16 --repeat "$@" > "$out/$mode.log"
  metrics "$mode"
done
python3 - "$out" <<'PY'
from pathlib import Path
import sys
def counters(name):
    lines = (Path(sys.argv[1])/(name+'.prom')).read_text().splitlines()
    return [sum(float(line.split()[-1]) for line in lines if line.startswith("vllm:prefix_cache_"+k+"_total{"))
            for k in ("hits","queries")]
before = counters("before")
for name in ("isolated","shared"):
    after = counters(name)
    hits, queries = (b-a for a,b in zip(before,after))
    print(name, hits, queries, hits/queries if queries else "no data")
    before = after
PY
