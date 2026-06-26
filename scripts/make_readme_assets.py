from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.common import project_path
from src.evaluation.visualize import save_experiment_figures


METRIC_FILES = {
    "BLIP Base": "outputs/evaluation/base_metrics.json",
    "BLIP Base LoRA": "outputs/evaluation/finetuned_metrics.json",
    "BLIP Large": "outputs/evaluation/large_metrics.json",
}


def _load_metric_rows() -> pd.DataFrame:
    rows = []
    for model_name, relative_path in METRIC_FILES.items():
        path = project_path(relative_path)
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "model": model_name,
                "BLEU-4": payload["BLEU-4"],
                "ROUGE-L": payload["ROUGE-L"],
                "METEOR": payload["METEOR"],
                "CIDEr": payload["CIDEr"],
                "Inference(s)": payload["average_inference_seconds"],
                "GPU(MB)": payload["peak_gpu_memory_mb"],
            }
        )
    return pd.DataFrame(rows)


def save_model_comparison(output_dir: str | Path) -> Path | None:
    frame = _load_metric_rows()
    if frame.empty:
        return None

    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    figure, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    metrics = ["BLEU-4", "ROUGE-L", "METEOR", "CIDEr"]
    frame.set_index("model")[metrics].plot(
        kind="bar",
        ax=axes[0],
        color=["#146c94", "#3a7d44", "#f59e0b", "#7c3aed"],
    )
    axes[0].set_title("完整测试集字幕指标对比")
    axes[0].set_xlabel("")
    axes[0].set_ylabel("Score")
    axes[0].tick_params(axis="x", rotation=18)
    axes[0].spines[["top", "right"]].set_visible(False)

    positions = list(range(len(frame)))
    axes[1].bar(
        [position - 0.18 for position in positions],
        frame["Inference(s)"],
        width=0.36,
        label="平均推理秒/图",
        color="#0f766e",
    )
    memory_axis = axes[1].twinx()
    memory_axis.bar(
        [position + 0.18 for position in positions],
        frame["GPU(MB)"],
        width=0.36,
        label="峰值显存 MB",
        color="#b45309",
    )
    axes[1].set_xticks(positions, frame["model"], rotation=18)
    axes[1].set_title("推理成本对比")
    axes[1].set_ylabel("Seconds")
    memory_axis.set_ylabel("MB")
    axes[1].spines[["top"]].set_visible(False)
    memory_axis.spines[["top"]].set_visible(False)
    left_handles, left_labels = axes[1].get_legend_handles_labels()
    right_handles, right_labels = memory_axis.get_legend_handles_labels()
    axes[1].legend(
        left_handles + right_handles,
        left_labels + right_labels,
        loc="upper left",
    )

    destination = project_path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / "model_comparison.png"
    figure.tight_layout()
    figure.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(figure)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate figures used by README.md")
    parser.add_argument("--output-dir", default="docs/assets")
    args = parser.parse_args()

    paths = save_experiment_figures(args.output_dir)
    comparison_path = save_model_comparison(args.output_dir)
    if comparison_path is not None:
        paths.append(comparison_path)
    for path in paths:
        print(path)


if __name__ == "__main__":
    main()
