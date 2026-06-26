from __future__ import annotations

import json
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.common import project_path

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False


def _empty_figure(title: str, message: str):
    figure, axis = plt.subplots(figsize=(7, 4))
    axis.set_title(title)
    axis.text(0.5, 0.5, message, ha="center", va="center", transform=axis.transAxes)
    axis.set_axis_off()
    figure.tight_layout()
    return figure


def data_distribution_figure():
    path = project_path("outputs/data/data_summary.json")
    if not path.exists():
        return _empty_figure("数据集划分", "请先运行数据准备命令")
    summary = json.loads(path.read_text(encoding="utf-8"))
    labels = ["训练集", "验证集", "测试集"]
    values = [
        summary["split_images"]["train"],
        summary["split_images"]["val"],
        summary["split_images"]["test"],
    ]
    figure, axes = plt.subplots(1, 2, figsize=(11, 4))
    bars = axes[0].bar(
        labels, values, color=["#146c94", "#f59e0b", "#3a7d44"]
    )
    axes[0].set_title("Flickr30k 图片级划分")
    axes[0].set_ylabel("图片数量")
    axes[0].bar_label(bars, labels=[f"{value:,}" for value in values])

    manifests = [
        project_path(f"outputs/data/{split}.csv")
        for split in ("train", "val", "test")
    ]
    existing = [manifest for manifest in manifests if manifest.exists()]
    if existing:
        captions = pd.concat(
            [pd.read_csv(manifest, usecols=["caption"]) for manifest in existing],
            ignore_index=True,
        )["caption"]
        lengths = captions.fillna("").str.split().str.len()
        axes[1].hist(
            lengths,
            bins=range(0, int(lengths.quantile(0.995)) + 2),
            color="#7c3aed",
            edgecolor="white",
        )
        axes[1].axvline(
            lengths.mean(),
            color="#b45309",
            linestyle="--",
            label=f"平均 {lengths.mean():.1f} 词",
        )
        axes[1].legend()
    axes[1].set_title("人工字幕长度分布")
    axes[1].set_xlabel("英文单词数")
    axes[1].set_ylabel("字幕数量")
    for axis in axes:
        axis.spines[["top", "right"]].set_visible(False)
    figure.tight_layout()
    return figure


def training_curves_figure():
    path = project_path("outputs/training/history.csv")
    if not path.exists():
        return _empty_figure("训练曲线", "完成训练后自动显示")
    frame = pd.read_csv(path)
    figure, axes = plt.subplots(2, 2, figsize=(11, 7))
    axes[0, 0].plot(
        frame["epoch"], frame["train_loss"], marker="o", label="Train"
    )
    axes[0, 0].plot(
        frame["epoch"], frame["val_loss"], marker="o", label="Validation"
    )
    axes[0, 0].set_title("Loss")
    axes[0, 0].legend()

    axes[0, 1].plot(
        frame["epoch"],
        frame["train_token_accuracy"],
        marker="o",
        label="Train",
    )
    axes[0, 1].plot(
        frame["epoch"],
        frame["val_token_accuracy"],
        marker="o",
        label="Validation",
    )
    axes[0, 1].set_title("Token Accuracy")
    axes[0, 1].legend()

    metric_columns = [
        name
        for name in ("BLEU-4", "ROUGE-L", "CIDEr")
        if name in frame.columns
    ]
    for name in metric_columns:
        axes[1, 0].plot(frame["epoch"], frame[name], marker="o", label=name)
    axes[1, 0].set_title("Caption Metrics")
    if metric_columns:
        axes[1, 0].legend()

    axes[1, 1].plot(
        frame["epoch"],
        frame["learning_rate"],
        marker="o",
        color="#b45309",
    )
    axes[1, 1].set_title("Learning Rate")
    for axis in axes.flat:
        axis.set_xlabel("Epoch")
        axis.spines[["top", "right"]].set_visible(False)
    figure.tight_layout()
    return figure


def comparison_table() -> pd.DataFrame:
    rows = []
    directory = project_path("outputs/evaluation")
    for preset in ("base", "finetuned", "large"):
        path = directory / f"{preset}_metrics.json"
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows.append(
            {
                "模型": preset,
                "BLEU-4": payload.get("BLEU-4"),
                "ROUGE-L": payload.get("ROUGE-L"),
                "METEOR": payload.get("METEOR"),
                "CIDEr": payload.get("CIDEr"),
                "平均推理时间(秒)": payload.get("average_inference_seconds"),
                "峰值显存(MB)": payload.get("peak_gpu_memory_mb"),
                "样本数": payload.get("samples"),
            }
        )
    if not rows:
        return pd.DataFrame(
            [
                {
                    "模型": "等待评估",
                    "BLEU-4": None,
                    "ROUGE-L": None,
                    "METEOR": None,
                    "CIDEr": None,
                    "平均推理时间(秒)": None,
                    "峰值显存(MB)": None,
                    "样本数": None,
                }
            ]
        )
    return pd.DataFrame(rows)


def save_experiment_figures(
    output_dir: str | Path = "outputs/figures",
) -> list[Path]:
    destination = project_path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    figures = {
        "data_distribution.png": data_distribution_figure(),
        "training_curves.png": training_curves_figure(),
    }
    paths = []
    for filename, figure in figures.items():
        path = destination / filename
        figure.savefig(path, dpi=180, bbox_inches="tight")
        plt.close(figure)
        paths.append(path)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description="Save experiment figures")
    parser.add_argument("--output-dir", default="outputs/figures")
    args = parser.parse_args()
    for path in save_experiment_figures(args.output_dir):
        print(path)


if __name__ == "__main__":
    main()
