"""Select the first twelve distinct medium-length contexts for the CPU pilot."""
import argparse
import json
from pathlib import Path


def select(rows, count=12):
    if count < 1:
        raise ValueError("count must be positive")
    seen, selected = set(), []
    for row in rows:
        context = row["context"]
        if context not in seen and 350 < len(context) < 650:
            selected.append(row)
            seen.add(context)
            if len(selected) == count:
                return selected
    raise ValueError(f"Only {len(selected)} eligible contexts, need {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(select(json.loads(args.source.read_text())), indent=2))
