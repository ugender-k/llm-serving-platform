# Failure log and drill checklist

The original ARM64 worker reported 0.61 GiB free at KV allocation and requested 4 GiB. The old Dockerfile comment did not enforce a cache size. Compose now supplies 268435456 bytes, pins the base runtime and avoids a second vLLM installation. This addresses the recorded allocation mismatch. Successful startup remains unconfirmed.

| Drill | Procedure | Pass evidence |
|---|---|---|
| Pod loss | Run bash scripts/failure.sh crash on lite | New pod UID, ready status and smoke response |
| Traffic spike | Run the standard load client | Capture queue, latency, errors and replica timeline |
| Stalled candidate | Run bash scripts/failure.sh rollback on healthy full | Abort flag, original stable hash, ready pods and successful prompt |
| Missing telemetry | Inspect failed analysis on missing candidate series | Analysis fails without promotion |
| Resource pressure | Inspect events and previous container logs after an allocation failure | Distinguish allocation error from OOMKilled and FailedScheduling |

The rollback drill deliberately replaces the candidate command with a failing process. Reapply the last healthy release settings after the drill. Do not exhaust host memory to simulate an OOM. Record timestamps, observed results and recovery time in each trial. All drills await execution.
