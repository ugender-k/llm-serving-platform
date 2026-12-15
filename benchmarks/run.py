"""Closed-loop streaming benchmark. All time values are seconds."""
import argparse
import hashlib
import uuid
import concurrent.futures
import json
import math
import platform
import time
import urllib.request
from pathlib import Path

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"


def parse(lines, start, clock=time.perf_counter):
    arrivals, usage = [], {}
    for line in lines:
        if not line.startswith(b"data:"):
            continue
        value = line[5:].strip()
        if value == b"[DONE]":
            break
        item = json.loads(value)
        if item.get("error"):
            raise ValueError(str(item["error"]))
        usage = item.get("usage") or usage
        if item.get("choices") and item["choices"][0]["delta"].get("content"):
            arrivals.append(clock()-start)
    else:
        raise ValueError("missing DONE")
    if not arrivals or not usage.get("completion_tokens"):
        raise ValueError("missing text or token usage")
    n = usage["completion_tokens"]
    return dict(first_text=arrivals[0], latency=clock()-start, tokens=n,
                inputs=usage["prompt_tokens"], gaps=[b-a for a,b in zip(arrivals, arrivals[1:])],
                tpot_est=(arrivals[-1]-arrivals[0])/(n-1) if n>1 and len(arrivals)>1 else None)


def request(args, prompt):
    body = dict(model=MODEL, messages=[dict(role="user",content=prompt)], temperature=0,
                max_tokens=args.limit, stream=True, stream_options=dict(include_usage=True))
    if getattr(args, "isolate_cache", False):
        body["cache_salt"] = uuid.uuid4().hex
    start = time.perf_counter()
    try:
        req = urllib.request.Request(args.url + "/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as stream:
            return parse(stream, start)
    except Exception as exc:
        return dict(error=str(exc), latency=time.perf_counter()-start)


def percentiles(values):
    values = sorted(x for x in values if x is not None)
    return {f"p{p}": values[math.ceil(len(values)*p/100)-1] if values else None for p in (50,95,99)}


def summarize(rows, duration):
    ok = [r for r in rows if "error" not in r]
    return dict(seconds=duration, error_rate=1-len(ok)/len(rows), rps=len(ok)/duration,
                tokens_per_second=sum(r["tokens"] for r in ok)/duration,
                chunk_gap=percentiles(g for r in ok for g in r["gaps"]),
                **{k:percentiles(r[k] for r in ok) for k in ("latency","first_text","tpot_est")})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("label")
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--dataset", default="data/squad_prompts.json")
    p.add_argument("--limit", type=int, default=64)
    p.add_argument("--count", type=int, default=40)
    p.add_argument("--levels", type=int, nargs="+", default=[1,2,4,8])
    p.add_argument("--repeat", action="store_true")
    p.add_argument("--isolate-cache", action="store_true",
                   help="Give each vLLM request a unique prefix-cache salt")
    args = p.parse_args()
    args.dataset_sha256 = hashlib.sha256(Path(args.dataset).read_bytes()).hexdigest()
    prompts = [x["context"]+"\n"+x["question"] for x in json.loads(Path(args.dataset).read_text())]
    if not prompts or min(args.count,args.limit,*args.levels)<1:
        p.error("require prompts and positive sizes")
    if args.repeat:
        prompts = prompts[:1]
    out = Path("runs")/(args.label+"-"+str(time.time_ns()))
    out.mkdir(parents=True)
    failed = False
    for c in args.levels:
        warm = request(args,"Say hello.")
        if "error" in warm:
            raise SystemExit(warm)
        with concurrent.futures.ThreadPoolExecutor(c) as pool:
            start = time.perf_counter()
            rows = list(pool.map(lambda i: request(args,prompts[i%len(prompts)]), range(args.count)))
            summary = summarize(rows,time.perf_counter()-start)
        report = dict(config=vars(args), platform=platform.platform(), concurrency=c, summary=summary, rows=rows)
        (out/f"{c}.json").write_text(json.dumps(report,indent=2))
        print(out,c,summary,flush=True)
        failed |= bool(summary["error_rate"])
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
