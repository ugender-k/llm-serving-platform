#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1
export AWS_PROFILE="${AWS_PROFILE:-default}" AWS_PAGER=""
manifest="$PWD/.local/aws/state.json"
field() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$manifest" "$1"; }
if [[ -f "$manifest" ]]; then
  export DEMO_KEY="$PWD/.local/aws/qwen-demo"
fi
key="${DEMO_KEY:-$HOME/.ssh/qwen-demo}"
export TF_VAR_public_key_path="$key.pub"
labtf() { terraform -chdir=infrastructure/aws "$@"; }
instance() {
  if [[ -f "$manifest" ]]; then field instance; else labtf output -raw instance_id; fi
}
state() {
  aws ec2 describe-instances --instance-ids "$1" --query "Reservations[0].Instances[0].$2" --output text
}
ssh_demo() {
  local id ip
  id=$(instance)
  ip=$(state "$id" PublicIpAddress)
  if [[ -z "$ip" || "$ip" == None ]]; then echo "Instance has no public address yet." >&2; exit 1; fi
  ssh -i "$key" -o IdentitiesOnly=yes -o HostKeyAlias="$id" -o ExitOnForwardFailure=yes "$@" "ec2-user@$ip"
}
case "${1:-}" in
  create)
    if [[ -f "$manifest" ]]; then echo "An SDK deployment already exists. Use start or import." >&2; exit 1; fi
    test -f "$key.pub" && test -f "$key" || { echo "Create your SSH key at $key first."; exit 1; }
    address=$(curl --max-time 10 -4fsS https://checkip.amazonaws.com)
    export TF_VAR_client_cidr="$address/32"
    aws sts get-caller-identity --query Account --output text
    labtf init
    labtf apply
    ;;
  status) state "$(instance)" '[State.Name,PublicIpAddress]' ;;
  start)
    id=$(instance)
    aws ec2 start-instances --instance-ids "$id"
    aws ec2 wait instance-running --instance-ids "$id"
    ;;
  stop) aws ec2 stop-instances --instance-ids "$(instance)" ;;
  shell) ssh_demo ;;
  tunnel) ssh_demo -N -L 127.0.0.1:18000:127.0.0.1:8000 ;;
  verify|benchmark)
    if [[ "$1" = benchmark ]]; then
      test -s runs/matched.json || { echo 'Prepare runs/matched.json first.' >&2; exit 1; }
      python3 benchmarks/cloud_report.py --check
    fi
    id=$(instance)
    current=$(state "$id" State.Name)
    case "$current" in
      stopped|running|pending) ;;
      *) echo "Unexpected instance state: $current"; exit 1 ;;
    esac
    finish_demo() {
      echo "Stopping demo instance..."
      aws ec2 stop-instances --instance-ids "$id" >/dev/null &&
        aws ec2 wait instance-stopped --instance-ids "$id" &&
        echo "Confirmed stopped." || { echo "Check EC2 immediately, stop unconfirmed." >&2; exit 1; }
    }
    trap finish_demo EXIT
    if [[ "$current" = stopped ]]; then aws ec2 start-instances --instance-ids "$id" >/dev/null; fi
    echo "Waiting for instance health checks..."
    aws ec2 wait instance-status-ok --instance-ids "$id"
    ip=$(state "$id" PublicIpAddress)
    if [[ "$1" = benchmark ]]; then
      bash scripts/cloud-benchmark.sh "$id" "$ip" "$key"
      exit 0
    fi
    echo "Verify the SSH fingerprint against EC2 console output on first use."
    ssh -o ConnectTimeout=15 -o IdentitiesOnly=yes -o HostKeyAlias="$id" -i "$key" "ec2-user@$ip" \
      'set -e; timeout 900 cloud-init status --wait || { sudo tail -30 /var/log/cloud-init-output.log; exit 1; }; systemctl is-active qwen-stop.timer; sudo docker ps -a --filter name=qwen; bash -s' < serving/smoke_test.sh
    ;;
  import)
    test -f "$manifest"
    export TF_VAR_client_cidr="$(field cidr)"
    labtf init
    for pair in aws_key_pair.lab:key aws_security_group.lab:group aws_instance.demo:instance; do
      labtf state show "${pair%:*}" >/dev/null 2>&1 || labtf import "${pair%:*}" "$(field "${pair#*:}")"
    done
    labtf plan
    ;;
  destroy)
    if [[ -f "$manifest" ]]; then
      labtf state show aws_instance.demo >/dev/null || { echo "Import the deployment first."; exit 1; }
    fi
    export TF_VAR_client_cidr=192.0.2.1/32
    labtf destroy ;;
  *) echo "Usage: bash scripts/aws-demo.sh {create|status|start|stop|shell|tunnel|verify|benchmark|import|destroy}"; exit 2 ;;
esac
