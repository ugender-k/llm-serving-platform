#!/usr/bin/env bash
# Called by aws-demo.sh with the instance ID, IP and key. No prompts in public output.
set -euo pipefail
id=$1 ip=$2 key=$3
out=$(mktemp -d runs/ec2-XXXXXXXX)
echo "Saving samples under $out"
tar -czf - -C benchmarks cloud.py run.py -C ../runs matched.json |
  ssh -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=12 -o IdentitiesOnly=yes \
    -o ServerAliveInterval=20 -o ServerAliveCountMax=3 -o HostKeyAlias="$id" -i "$key" "ec2-user@$ip" '
    set -eu
    tmp=$(mktemp -d)
    trap "rm -rf -- $tmp" EXIT
    cd "$tmp"
    tar xzf -
    systemctl is-active --quiet qwen-stop.timer
    for i in {1..180}; do
      if curl -fs --max-time 3 http://127.0.0.1:8000/health >/dev/null; then
        exec_timeout=2400
        timeout "$exec_timeout" python3 cloud.py
        exit 0
      fi
      sleep 3
    done
    echo "Model did not become ready" >&2
    exit 1' > "$out/raw.jsonl"
python3 benchmarks/cloud_report.py "$out"
