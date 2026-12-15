"""Generate a Markdown comparison and optional figure from measured runs."""
import argparse
import json
from pathlib import Path


def report(paths, plots=False):
    table = ["# CPU inference measurements", "",
             "|Run|Clients|Requests|Errors %|Output tok/s|RPS|P50 s|P95 s|P99 s|First text P95 s|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    if plots:
        import matplotlib.pyplot as plt
        fig, axes = plt.subplots(1,2,figsize=(11,4),layout="constrained")
    for path in paths:
        results = sorted([json.loads(f.read_text()) for f in path.glob("*.json")],key=lambda d:d["concurrency"])
        if not results:
            raise ValueError(f"No measurements in {path}")
        for result in results:
            s = result["summary"]
            row = [path.name,result["concurrency"],len(result["rows"]),100*s["error_rate"],
                   s["tokens_per_second"],s["rps"],*map(s["latency"].get,("p50","p95","p99")),s["first_text"]["p95"]]
            table.append("|"+"|".join("—" if v is None else f"{v:.3f}" if isinstance(v,float) else str(v) for v in row)+"|")
        if plots:
            x = [r["concurrency"] for r in results]
            for ax,values,label in zip(axes,([r["summary"]["tokens_per_second"] for r in results],
                                              [r["summary"]["latency"]["p95"] for r in results]),
                                       ("Output tokens / second","P95 latency (s)")):
                ax.plot(x,values,"o-",label=path.name.rsplit("-",1)[0])
                ax.set(xlabel="Concurrent clients",ylabel=label)
                ax.legend()
    if plots:
        fig.savefig("runs/comparison.png",dpi=180)
    return "\n".join(table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths",nargs="+",type=Path)
    parser.add_argument("--plots",action="store_true")
    args = parser.parse_args()
    print(report(args.paths,args.plots))
