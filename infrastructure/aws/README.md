# On-demand Mumbai demo

The public [portfolio](https://ugender-k.github.io/llm-serving-platform/) is independent of AWS. This optional private deployment runs one CPU model without Kubernetes. The 8 GiB host uses a 1024-token context, one active sequence and 128 MiB KV cache. The portfolio shows both Mumbai EC2 and local M5 measurements.

## First session

Use an authenticated AWS CLI v2 profile with EC2 permissions, Terraform 1.7+, OpenSSH and a default VPC with public subnets in Mumbai. Verify the account, remaining credits, eligible instance and AMI in AWS before approving a plan. Do not upgrade to a paid plan for this demo. Run from the repository root.

```sh
export AWS_PROFILE=your-profile
aws sts get-caller-identity
mkdir -p ~/.ssh
test -e ~/.ssh/qwen-demo || ssh-keygen -t ed25519 -f ~/.ssh/qwen-demo
bash scripts/aws-demo.sh create
bash scripts/aws-demo.sh status
bash scripts/aws-demo.sh shell
```

The create command obtains your IPv4 address from AWS and restricts SSH to that address. Check the plan for one instance, one key pair and one security group. Keep the Terraform state local. If your IP changes, review a new plan before applying. A newer Amazon Linux AMI may trigger replacement.

Check the host key against EC2 console output before accepting it. Inside the SSH session verify startup and the timer.

```sh
sudo cloud-init status --wait
systemctl list-timers qwen-stop.timer
sudo docker logs --tail 40 qwen
curl -fsS http://127.0.0.1:8000/health
exit
```

If startup fails, inspect /var/log/cloud-init-output.log and stop the instance. Use the EC2 console if local credentials or state become unavailable.

## Demo and shutdown

Keep the tunnel open in a separate terminal with the same AWS_PROFILE. The playground stays on the Mac. Port 18000 avoids conflicts with local inference.

```sh
bash scripts/aws-demo.sh tunnel
# In another terminal
bash serving/smoke_test.sh 127.0.0.1 18000
DEMO_TARGET=aws make ui
```

Stop the playground and tunnel with Ctrl-C. **Closing the tunnel does not stop billing.** Run the following and confirm the stopped state in EC2.

```sh
bash scripts/aws-demo.sh stop
bash scripts/aws-demo.sh status
```

For another session use start, then shell and tunnel. The boot timer requests shutdown two hours after each boot. It depends on successful initialization and is not a spending cap. A stopped instance retains the encrypted 40 GiB disk, which can consume credits. To remove the lab and its disk, review and confirm `bash scripts/aws-demo.sh destroy`. Check the EC2 console for remaining volumes.

## Existing SDK deployment

If this checkout contains an ignored `.local/aws/state.json`, the control script uses those resource IDs and the SSH key at `.local/aws/qwen-demo`. Keep the key private and back it up securely. Do not create a second stack. The profile defaults to `default`. If your public IP changes, update the demo security group's single SSH source before connecting.

Use `bash scripts/aws-demo.sh verify` for a short session. It starts a stopped instance, waits for EC2 checks, checks cloud-init and the shutdown timer, then runs the Paris smoke test over SSH. It requests a stop on exit, including after a failed test. Confirm the stopped state in EC2 if the command is interrupted.

### Adopt the existing deployment

From the repository root use the same AWS account that owns the demo.
The wrapper reads the original AMI, subnet, key, VPC and SSH source from the
private launch manifest. It verifies the live instance and public key and
rejects Terraform bindings to unrelated managed resources.

```sh
bash scripts/aws-demo.sh import
bash scripts/aws-demo.sh plan
```

Import resumes from matching local state. The second command only checks
the bindings and plans. Neither command starts EC2 or applies a plan.
A nonzero exit can mean the plan detected changes. Inspect the output before
continuing. A stopped instance has no public IPv4 address, so the adoption
configuration leaves that property computed. Fresh creates request a public
address explicitly.

Use the wrapper for subsequent plans. Bare Terraform commands lack the SDK
launch variables. The imported public key is checked by the wrapper because
the Terraform provider may omit its material on import. To rotate it, review
an explicit replacement separately. The original bootstrap content remains
part of the plan. Keep the manifest, SSH key, state and backups private.
After intentional destruction the old manifest is historical. Archive it
before using the fresh-create path.
