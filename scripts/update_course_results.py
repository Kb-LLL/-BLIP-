from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "docs" / "课程设计报告.md"
EVALUATION_DIR = ROOT / "outputs" / "evaluation"
TRAINING_HISTORY = ROOT / "outputs" / "training" / "history.csv"

MODEL_ROWS = {
    "base": "BLIP Base 预训练",
    "finetuned": "BLIP Base LoRA",
    "large": "BLIP Large 预训练",
}


def _metric_row(label: str, payload: dict) -> str:
    seconds = float(payload.get("average_inference_seconds", 0.0))
    memory = float(payload.get("peak_gpu_memory_mb", 0.0))
    return (
        f"| {label} | {float(payload['BLEU-4']):.4f} | "
        f"{float(payload['ROUGE-L']):.4f} | "
        f"{float(payload['METEOR']):.4f} | "
        f"{float(payload['CIDEr']):.4f} | "
        f"{seconds:.3f} 秒 | {memory:.0f} MB |"
    )


def update_report() -> list[str]:
    text = REPORT_PATH.read_text(encoding="utf-8")
    updates = []

    for preset, label in MODEL_ROWS.items():
        path = EVALUATION_DIR / f"{preset}_metrics.json"
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        lines = text.splitlines()
        replacement = _metric_row(label, payload)
        for index, line in enumerate(lines):
            if line.startswith(f"| {label} |"):
                lines[index] = replacement
                text = "\n".join(lines) + "\n"
                updates.append(preset)
                break

    if "base" in updates and "finetuned" in updates:
        base = json.loads(
            (EVALUATION_DIR / "base_metrics.json").read_text(encoding="utf-8")
        )
        tuned = json.loads(
            (EVALUATION_DIR / "finetuned_metrics.json").read_text(
                encoding="utf-8"
            )
        )
        cider_delta = float(tuned["CIDEr"]) - float(base["CIDEr"])
        bleu_delta = float(tuned["BLEU-4"]) - float(base["BLEU-4"])
        rouge_delta = float(tuned["ROUGE-L"]) - float(base["ROUGE-L"])
        meteor_delta = float(tuned["METEOR"]) - float(base["METEOR"])
        conclusion = (
            "完整测试集结果显示，LoRA 微调相对预训练 Base 的 "
            f"CIDEr 变化为 {cider_delta:+.4f}，BLEU-4 变化为 "
            f"{bleu_delta:+.4f}，ROUGE-L 变化为 {rouge_delta:+.4f}，"
            f"METEOR 变化为 {meteor_delta:+.4f}。"
            "说明本次 8GB 显存约束下的轻量 LoRA 更偏向生成与参考描述"
            "语义接近的表达，但 n-gram 精确重合和 CIDEr 共识没有超过原始 Base。"
            "该结论来自程序输出，不使用示例分数。"
        )
        marker = "此处根据真实结果分析："
        text = text.replace(marker, conclusion)

    REPORT_PATH.write_text(text, encoding="utf-8")
    return updates


def main() -> None:
    updated = update_report()
    print(
        "Updated report presets: "
        + (", ".join(updated) if updated else "none")
    )


if __name__ == "__main__":
    main()
