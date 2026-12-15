#!/bin/bash
set -euo pipefail
# Arm the shutdown timer before downloading anything. Re-arm on each boot.
cat >/etc/systemd/system/qwen-stop.service <<'UNIT'
[Unit]
Description=Stop the lab VM
[Service]
Type=oneshot
ExecStart=/usr/bin/systemctl poweroff
UNIT
cat >/etc/systemd/system/qwen-stop.timer <<'UNIT'
[Unit]
Description=Limit a demo session to two hours after boot
[Timer]
OnBootSec=2h
Unit=qwen-stop.service
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now qwen-stop.timer
dnf install -y docker
systemctl enable --now docker
docker volume create hf-cache
docker run -d --name qwen --restart unless-stopped --shm-size 1g \
  -v hf-cache:/root/.cache/huggingface -p 127.0.0.1:8000:8000 \
  -e OMP_NUM_THREADS=2 --entrypoint vllm vllm/vllm-openai-cpu:v0.31.0 \
  serve Qwen/Qwen2.5-1.5B-Instruct --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 \
  --host 0.0.0.0 --enforce-eager --max-model-len 1024 --max-num-seqs 1 \
  --kv-cache-memory-bytes 134217728
