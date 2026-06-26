from __future__ import annotations

import argparse
import subprocess
import sys
from itertools import product
from pathlib import Path

import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the planned LoRA search")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--train-samples", type=int, default=2543)
    parser.add_argument("--val-samples", type=int, default=512)
    parser.add_argument("--metric-samples", type=int, default=64)
    args = parser.parse_args()

    search_root = Path("outputs/search")
    search_root.mkdir(parents=True, exist_ok=True)
    for learning_rate, rank in product((2e-5, 5e-5, 1e-4), (8, 16)):
        run_name = f"lr_{learning_rate:g}_rank_{rank}"
        run_dir = search_root / run_name
        if (run_dir / "training_summary.json").exists():
            print(f"Skipping completed run: {run_name}")
            continue
        command = [
            sys.executable,
            "-m",
            "src.training.train",
            "--learning-rate",
            str(learning_rate),
            "--lora-rank",
            str(rank),
            "--epochs",
            str(args.epochs),
            "--max-train-samples",
            str(args.train_samples),
            "--max-val-samples",
            str(args.val_samples),
            "--metric-samples",
            str(args.metric_samples),
            "--output-dir",
            str(run_dir),
        ]
        print("Running:", " ".join(command))
        subprocess.run(command, check=True)

    rows = []
    for history_path in sorted(search_root.glob("*/history.csv")):
        frame = pd.read_csv(history_path)
        if frame.empty:
            continue
        best_index = frame["CIDEr"].idxmax()
        row = frame.loc[best_index].to_dict()
        row["run"] = history_path.parent.name
        rows.append(row)
    if rows:
        summary = pd.DataFrame(rows).sort_values(
            ["CIDEr", "val_loss"], ascending=[False, True]
        )
        summary.to_csv(search_root / "search_summary.csv", index=False)
        print(summary[["run", "CIDEr", "BLEU-4", "val_loss"]].to_string(index=False))


if __name__ == "__main__":
    main()
