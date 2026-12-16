"""Pull successful main images into the existing, single-replica local lab."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
REPO = "ugender-k/llm-serving-platform"
IMAGE = "ghcr.io/" + REPO
HELM = ["helm", "--kube-context", "kind-inference", "-n", "lab"]
WAIT = ["--wait", "--timeout", "8m"]


def output(*cmd):
    return subprocess.check_output(cmd, cwd=ROOT, text=True, timeout=120).strip()


def api(path):
    return json.loads(output("gh", "api", f"repos/{REPO}/{path}"))


def head():
    sha = api("commits/main")["sha"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid main commit")
    return sha


def eligible(runs, sha):
    checks = {}
    for run in sorted(runs, key=lambda r: r["id"]):
        if run["head_sha"] == sha and run["event"] == "push" and run["head_branch"] == "main":
            checks[run["path"]] = run
    platform = checks.get(".github/workflows/platform.yml")
    if not platform or platform["conclusion"] != "success":
        return None
    kind = checks.get(".github/workflows/kind.yml")
    if kind and kind["conclusion"] != "success":
        return None
    return platform["id"]


def pinned_image(sha, logs):
    prefix = re.escape(f"pushing manifest for {IMAGE}:{sha}@")
    found = set(re.findall(prefix + r"(sha256:[0-9a-f]{64})\b", logs))
    if len(found) != 1:
        raise ValueError("Expected one pushed manifest for this commit")
    return IMAGE + "@" + found.pop()


def published(sha):
    runs = api(f"actions/runs?branch=main&event=push&head_sha={sha}")["workflow_runs"]
    run = eligible(runs, sha)
    if not run:
        return None
    jobs = api(f"actions/runs/{run}/jobs")["jobs"]
    job, = [j for j in jobs if j["name"] == "publish" and j["conclusion"] == "success"]
    # Keep build output in memory. Only the validated digest leaves this function.
    logs = output("gh", "api", "--allow-escape-sequences",
                  f"repos/{REPO}/actions/jobs/{job['id']}/logs")
    return pinned_image(sha, logs)


def status():
    info = json.loads(output(*HELM, "status", "lab", "-o", "json"))
    if info["info"]["status"] != "deployed":
        raise RuntimeError("Expected a deployed lab release")
    return info["version"], info["config"]


def smoke():
    subprocess.run(["bash", "scripts/kind-smoke.sh"], cwd=ROOT, check=True, timeout=240)


def promote(sha, image, revision):
    # Helm handles readiness failures. An application failure needs explicit rollback.
    version = output("helm", "version", "--short")
    atomic = "--rollback-on-failure" if version.startswith("v4.") else "--atomic"
    subprocess.run([*HELM, "upgrade", "lab", "k8s", "--reuse-values", atomic,
                    "--set-string", "image=" + image, "--set-string", "releaseId=" + sha,
                    *WAIT], cwd=ROOT, check=True)
    try:
        smoke()
    except (subprocess.SubprocessError, KeyboardInterrupt):
        current, values = status()
        if current != revision + 1 or values.get("releaseId") != sha:
            raise RuntimeError("Helm release changed during smoke test. Inspect lab history.")
        subprocess.run([*HELM, "rollback", "lab", str(revision), *WAIT], check=True)
        smoke()
        raise


def reconcile(plan=False):
    sha = head()
    revision, values = status()
    if values.get("canary") or values.get("autoscale") or not values.get("offline"):
        raise RuntimeError("Use the offline single-replica deployment")
    if values.get("releaseId") == sha and re.fullmatch(
            re.escape(IMAGE) + r"@sha256:[0-9a-f]{64}", values.get("image", "")):
        print("Already deployed", sha, flush=True)
        return
    image = published(sha)
    if not image:
        print("No eligible build for", sha, flush=True)
        return
    print(sha, image, flush=True)
    if plan:
        return
    if head() != sha or status()[0] != revision:
        raise RuntimeError("Main or the lab changed during verification")
    promote(sha, image, revision)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true")
    mode.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    (ROOT / "runs").mkdir(exist_ok=True)
    with (ROOT / "runs/delivery.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        while True:
            reconcile(args.plan)
            if not args.watch:
                return
            time.sleep(120)


if __name__ == "__main__":
    main()
