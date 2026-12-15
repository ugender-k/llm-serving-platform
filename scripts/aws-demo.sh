#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_REGION=ap-south-1 AWS_DEFAULT_REGION=ap-south-1
: "${AWS_PROFILE:?Set AWS_PROFILE to your signed-in AWS CLI profile}"
key="${DEMO_KEY:-$HOME/.ssh/qwen-demo}"
export TF_VAR_public_key_path="$key.pub"
labtf() { terraform -chdir=infrastructure/aws "$@"; }
instance() { labtf output -raw instance_id; }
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
  destroy)
    export TF_VAR_client_cidr=192.0.2.1/32
    labtf destroy ;;
  *) echo "Usage: bash scripts/aws-demo.sh {create|status|start|stop|shell|tunnel|destroy}"; exit 2 ;;
esac
