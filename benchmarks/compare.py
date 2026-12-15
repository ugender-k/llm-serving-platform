"""Compare matched CPU runs and save compact, prompt-free evidence."""
import argparse
import csv
import json
from pathlib import Path


def compare(paths):
    rows, expected = [], None
    for path in paths:
        reports = sorted((json.loads(f.read_text()) for f in path.glob("*.json")),
                         key=lambda d: d["concurrency"])
        if not reports:
            raise ValueError(f"No data in {path}")
        workload = []
        for report in reports:
            cfg, measurements, s = report["config"], report["rows"], report["summary"]
            if s["error_rate"] or len(measurements) != cfg["count"]:
                raise ValueError(f"Incomplete run in {path}")
            workload.append((cfg["dataset_sha256"], cfg["limit"], cfg["repeat"],
                             report["concurrency"], [r["inputs"] for r in measurements]))
            rows.append(dict(engine=cfg["label"], clients=report["concurrency"],
                             requests=len(measurements), prompt_tokens=sum(workload[-1][-1]),
                             generated=sum(r["tokens"] for r in measurements),
                             output_per_s=round(s["tokens_per_second"],3),
                             median_s=round(s["latency"]["p50"],3),
                             p95_s=round(s["latency"]["p95"],3)))
        if expected is not None and expected != workload:
            raise ValueError(f"Input tokens or experiment settings differ in {path}")
        expected = workload
    return rows


def plot(rows, output):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11,5))
    fig.subplots_adjust(left=.07,right=.97,top=.72,bottom=.23,wspace=.25)
    fig.text(.055,.91,"Qwen2.5 1.5B  /  CPU inference",fontsize=19,weight="bold",color="#182836")
    fig.text(.055,.845,"Apple M5    •    12 SQuAD prompts per point    •    16-token cap    •    Greedy decoding",color="#465765")
    for ax, key, title in zip(axes,["output_per_s","median_s"],["Output tokens per second","Median response time (s)"]):
        for name in dict.fromkeys(r["engine"] for r in rows):
            series = [r for r in rows if r["engine"] == name]
            x = [r["clients"] for r in series]
            ax.plot(x,[r[key] for r in series],marker="o",linewidth=2.5,label=name)
            ax.set_xticks(x)
        ax.set_ylim(bottom=0)
        ax.set_xlabel("Concurrent clients")
        ax.set_title(title,loc="left",weight="bold",pad=12)
        ax.spines[["top","right","left"]].set_visible(False)
        ax.grid(axis="y",alpha=.25)
    fig.legend(*axes[0].get_legend_handles_labels(),loc="lower center",ncol=3,frameon=False)
    fig.savefig(output,dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths",nargs="+",type=Path)
    parser.add_argument("--out",type=Path,default=Path("runs/comparison"))
    args = parser.parse_args()
    rows = compare(args.paths)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.with_suffix(".csv").open("w",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    plot(rows,args.out.with_suffix(".png"))
