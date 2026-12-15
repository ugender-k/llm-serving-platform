"""
Pulls a small sample of (context, question) pairs from SQuAD v2.

Important scope note: this project does NOT fine-tune on SQuAD. These pairs
are only used as a realistic, varied-length *traffic generator* for load
testing in Phase 6 — standing in for "a real user asking a real question
with real context" instead of a single hardcoded test string. See
docs/decisions.md #4.

Usage:
    python data/fetch_squad_prompts.py --n 200 --out data/squad_prompts.json
"""
import argparse
import json
import urllib.request

SQUAD_V2_DEV_URL = "https://rajpurkar.github.io/SQuAD-explorer/dataset/dev-v2.0.json"


def fetch_squad_prompts(n: int):
    with urllib.request.urlopen(SQUAD_V2_DEV_URL) as resp:
        data = json.load(resp)

    prompts = []
    for article in data["data"]:
        for para in article["paragraphs"]:
            context = para["context"]
            for qa in para["qas"]:
                if qa.get("is_impossible"):
                    continue
                prompts.append({"context": context, "question": qa["question"]})
                if len(prompts) >= n:
                    return prompts
    return prompts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=200, help="number of prompts to pull")
    parser.add_argument("--out", default="data/squad_prompts.json")
    args = parser.parse_args()

    prompts = fetch_squad_prompts(args.n)
    with open(args.out, "w") as f:
        json.dump(prompts, f, indent=2)
    print(f"Wrote {len(prompts)} prompts to {args.out}")


if __name__ == "__main__":
    main()
