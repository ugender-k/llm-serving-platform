"""Read-only EC2 checks and local state identity guards for SDK adoption."""
import json
import os
from pathlib import Path
import subprocess
import sys


ADDRESSES = {"aws_key_pair.lab": "key", "aws_security_group.lab": "group",
             "aws_instance.demo": "instance"}


def validate_instance(manifest, instance):
    expected = (manifest["instance"], manifest["key"], manifest["ami"],
                manifest["subnet"], manifest["vpc"], [manifest["group"]])
    actual = (instance["InstanceId"], instance["KeyName"], instance["ImageId"],
              instance["SubnetId"], instance["VpcId"],
              [g["GroupId"] for g in instance["SecurityGroups"]])
    if actual != expected or manifest["key"] != manifest["name"]:
        raise ValueError("Live EC2 identity differs from the SDK manifest")


def verify_state(manifest, resources, complete=False):
    for address, resource in resources.items():
        if address not in ADDRESSES or resource != manifest[ADDRESSES[address]]:
            raise ValueError(f"Unexpected Terraform state binding at {address}")
    if complete and set(resources) != set(ADDRESSES):
        raise ValueError("Missing resource in Terraform state")


def run(*cmd):
    return subprocess.check_output(cmd, text=True, timeout=180)


def main():
    path = Path(".local/aws/state.json")
    m = json.loads(path.read_text())
    os.environ["TF_VAR_existing"] = json.dumps({k: m[k] for k in ("name", "ami", "subnet", "vpc")})
    os.environ["TF_VAR_client_cidr"] = m["cidr"]
    instance = json.loads(run("aws", "ec2", "describe-instances", "--instance-ids",
                              m["instance"], "--output", "json"))["Reservations"][0]["Instances"][0]
    validate_instance(m, instance)
    public_key = run("aws", "ec2", "describe-key-pairs", "--key-names", m["key"],
                     "--include-public-key", "--query", "KeyPairs[0].PublicKey", "--output", "text")
    if public_key.split()[:2] != Path(os.environ["TF_VAR_public_key_path"]).read_text().split()[:2]:
        raise ValueError("EC2 public key differs from local public key")
    tf = ["terraform", "-chdir=infrastructure/aws"]
    subprocess.run(tf + ["init", "-input=false", "-lockfile=readonly"], check=True)

    def bindings():
        data = json.loads(run(*tf, "show", "-json"))
        root = data.get("values", {}).get("root_module", {})
        if root.get("child_modules"):
            raise ValueError("Unexpected modules in lab state")
        return {r["address"]: r["values"]["id"] for r in root.get("resources", [])
                if r["mode"] == "managed"}

    current = bindings()
    verify_state(m, current)
    if sys.argv[1] == "import":
        for address, key in ADDRESSES.items():
            if address not in current:
                subprocess.run(tf + ["import", "-input=false", address, m[key]], check=True)
    verify_state(m, bindings(), complete=True)
    if sys.argv[1] == "destroy":
        subprocess.run(tf + ["destroy"], check=True)
        return
    result = subprocess.run(tf + ["plan", "-input=false", "-detailed-exitcode"])
    if result.returncode == 2:
        raise SystemExit("Plan differs. Review changes locally. No apply was performed.")
    result.check_returncode()
    print("All three Terraform bindings verified. No changes.")


if __name__ == "__main__":
    main()
