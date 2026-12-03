"""Generate a synthetic dataset JSONL (transcript + ground truth per line).

Usage: cd /app/backend && python scripts/generate_dataset.py --n 100000 --out data/dataset.jsonl
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend root

import argparse
import json
from pathlib import Path

from benchmark.generator import generate_dataset


def main() -> None:
    parser = argparse.ArgumentParser(description="SentinelTrace synthetic dataset generator")
    parser.add_argument("--n", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--length-profile", default="medium",
                        choices=["short", "medium", "long", "mixed"])
    parser.add_argument("--out", default="data/dataset.jsonl")
    args = parser.parse_args()

    dataset = generate_dataset(args.n, seed=args.seed, length_profile=args.length_profile)
    out_path = Path(__file__).resolve().parent.parent / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as handle:
        for transcript in dataset:
            handle.write(json.dumps(transcript) + "\n")
    print(f"wrote {len(dataset):,} transcripts to {out_path}")


if __name__ == "__main__":
    main()
