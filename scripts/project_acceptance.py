from __future__ import annotations

import argparse
import csv
import json
import sys
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@dataclass
class Check:
    name: str
    status: str
    detail: str


def _exists(relative: str, minimum_bytes: int = 1) -> bool:
    path = ROOT / relative
    return path.is_file() and path.stat().st_size >= minimum_bytes


def _check_data() -> list[Check]:
    checks = []
    summary_path = ROOT / "outputs" / "data" / "data_summary.json"
    if not summary_path.exists():
        return [Check("Flickr30k数据摘要", "FAIL", "缺少 data_summary.json")]

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    observed = {
        "images": summary.get("total_images"),
        "captions": summary.get("total_captions"),
        "train_images": summary.get("split_images", {}).get("train"),
        "val_images": summary.get("split_images", {}).get("val"),
        "test_images": summary.get("split_images", {}).get("test"),
    }
    expected = {
        "images": 31783,
        "captions": 158915,
        "train_images": 25426,
        "val_images": 3178,
        "test_images": 3179,
    }
    mismatches = {
        key: (observed[key], value)
        for key, value in expected.items()
        if observed[key] != value
    }
    checks.append(
        Check(
            "Flickr30k数据规模",
            "PASS" if not mismatches else "FAIL",
            "31,783图/158,915字幕，划分25,426/3,178/3,179"
            if not mismatches
            else f"字段不匹配：{mismatches}",
        )
    )

    split_names: dict[str, set[str]] = {}
    for split in ("train", "val", "test"):
        path = ROOT / "outputs" / "data" / f"{split}.csv"
        if not path.exists():
            checks.append(Check(f"{split}清单", "FAIL", f"缺少 {path.name}"))
            continue
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            split_names[split] = {
                row["image_name"] for row in csv.DictReader(handle)
            }
    if len(split_names) == 3:
        overlap = (
            split_names["train"] & split_names["val"]
            | split_names["train"] & split_names["test"]
            | split_names["val"] & split_names["test"]
        )
        checks.append(
            Check(
                "图片级划分无泄漏",
                "PASS" if not overlap else "FAIL",
                "三个集合图片名无交叉"
                if not overlap
                else f"发现 {len(overlap)} 张重复图片",
            )
        )
    return checks


def _check_training() -> list[Check]:
    checks = []
    adapter = ROOT / "outputs" / "training" / "best_adapter"
    adapter_ready = (
        adapter.is_dir()
        and any(adapter.glob("adapter_model.*"))
        and (adapter / "adapter_config.json").exists()
    )
    checks.append(
        Check(
            "最佳LoRA权重",
            "PASS" if adapter_ready else "FAIL",
            str(adapter.relative_to(ROOT)),
        )
    )

    history_path = ROOT / "outputs" / "training" / "history.csv"
    if not history_path.exists():
        checks.append(Check("训练历史", "FAIL", "缺少 history.csv"))
    else:
        with history_path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        required = {
            "train_loss",
            "val_loss",
            "train_token_accuracy",
            "val_token_accuracy",
            "BLEU-4",
            "ROUGE-L",
            "CIDEr",
        }
        missing = required - set(rows[0] if rows else {})
        checks.append(
            Check(
                "训练历史",
                "PASS" if rows and not missing else "FAIL",
                f"{len(rows)}轮，字段完整"
                if rows and not missing
                else f"缺少字段：{sorted(missing)}",
            )
        )
    return checks


def _check_evaluation() -> list[Check]:
    checks = []
    for preset, label in (
        ("base", "BLIP Base"),
        ("finetuned", "BLIP Base LoRA"),
        ("large", "BLIP Large"),
    ):
        path = ROOT / "outputs" / "evaluation" / f"{preset}_metrics.json"
        if not path.exists():
            checks.append(Check(f"{label}完整评估", "WARN", "等待评估 JSON"))
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        samples = int(payload.get("samples", 0))
        required = {
            "BLEU-1",
            "BLEU-2",
            "BLEU-3",
            "BLEU-4",
            "ROUGE-1",
            "ROUGE-2",
            "ROUGE-L",
            "METEOR",
            "CIDEr",
        }
        missing = required - payload.keys()
        checks.append(
            Check(
                f"{label}完整评估",
                "PASS" if samples == 3179 and not missing else "FAIL",
                f"{samples}张测试图，指标完整"
                if samples == 3179 and not missing
                else f"samples={samples}，缺少={sorted(missing)}",
            )
        )
    return checks


def _hf_model_cached(repo_name: str, weight_names: tuple[str, ...]) -> bool:
    cache = (
        ROOT
        / "models"
        / "huggingface"
        / "hub"
        / f"models--{repo_name.replace('/', '--')}"
        / "snapshots"
    )
    if not cache.exists():
        return False
    return any(
        path.name in weight_names and path.stat().st_size > 1_000_000
        for path in cache.rglob("*")
        if path.is_file()
    )


def _check_models() -> list[Check]:
    models = (
        (
            "BLIP Base缓存",
            _hf_model_cached(
                "Salesforce/blip-image-captioning-base",
                ("model.safetensors", "pytorch_model.bin"),
            ),
        ),
        (
            "BLIP Large缓存",
            _hf_model_cached(
                "Salesforce/blip-image-captioning-large",
                ("model.safetensors", "pytorch_model.bin"),
            ),
        ),
        (
            "OPUS-MT缓存",
            _hf_model_cached(
                "Helsinki-NLP/opus-mt-en-zh",
                ("model.safetensors", "pytorch_model.bin"),
            ),
        ),
        (
            "多语言MiniLM缓存",
            _hf_model_cached(
                "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                ("model.safetensors", "pytorch_model.bin"),
            ),
        ),
    )
    checks = [
        Check(name, "PASS" if ready else "WARN", "可离线加载" if ready else "未缓存")
        for name, ready in models
    ]

    tts_root = ROOT / "models" / "coqui"
    tts_ready = any(tts_root.rglob("model*.pth")) and any(
        tts_root.rglob("config*.json")
    )
    checks.append(
        Check(
            "Coqui Baker缓存",
            "PASS" if tts_ready else "WARN",
            "可离线合成" if tts_ready else "等待下载与语音验收",
        )
    )

    pkuseg_root = ROOT / "models" / "pkuseg" / "spacy_ontonotes"
    pkuseg_ready = pkuseg_root.is_dir() and any(pkuseg_root.rglob("*"))
    checks.append(
        Check(
            "pkuseg中文分词缓存",
            "PASS" if pkuseg_ready else "WARN",
            "可离线分词" if pkuseg_ready else "等待下载",
        )
    )

    verify_dir = ROOT / "outputs" / "tts_verify"
    audio_outputs = [
        path
        for path in verify_dir.glob("*")
        if path.suffix.lower() in {".mp3", ".wav"} and path.stat().st_size > 1000
    ]
    checks.append(
        Check(
            "中文语音验收文件",
            "PASS" if audio_outputs else "WARN",
            f"{len(audio_outputs)}个可播放音频"
            if audio_outputs
            else "尚未生成验证音频",
        )
    )
    return checks


def _check_materials() -> list[Check]:
    checks = []
    for relative, label in (
        ("outputs/figures/data_distribution.png", "数据分布图"),
        ("outputs/figures/training_curves.png", "训练曲线图"),
        ("课程设计报告-初稿.docx", "课程报告Word"),
        ("答辩演示文稿-初稿.pptx", "答辩PPT"),
    ):
        checks.append(
            Check(
                label,
                "PASS" if _exists(relative, 1000) else "FAIL",
                relative,
            )
        )

    demo_count = len(
        [
            path
            for path in (ROOT / "demo_images").glob("*")
            if path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        ]
    )
    checks.append(
        Check(
            "演示图片",
            "PASS" if demo_count >= 3 else "WARN",
            f"{demo_count}张精选图片",
        )
    )

    packages = sorted(
        (ROOT / "submission").glob("*.zip"),
        key=lambda path: path.stat().st_mtime,
    )
    if not packages:
        checks.append(Check("轻量提交包", "WARN", "尚未生成"))
    else:
        latest = packages[-1]
        with zipfile.ZipFile(latest) as archive:
            valid_zip = archive.testzip() is None
        size_mb = latest.stat().st_size / 1024 / 1024
        checks.append(
            Check(
                "轻量提交包",
                "PASS" if valid_zip and size_mb < 200 else "FAIL",
                f"{latest.name}，{size_mb:.2f}MB",
            )
        )
    return checks


def run_acceptance() -> list[Check]:
    return [
        *_check_data(),
        *_check_training(),
        *_check_evaluation(),
        *_check_models(),
        *_check_materials(),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="检查课程设计关键验收项")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="将 WARN 也视为失败",
    )
    args = parser.parse_args()

    checks = run_acceptance()
    destination = ROOT / "outputs" / "acceptance" / "acceptance_report.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "python": sys.version.split()[0],
        "checks": [asdict(check) for check in checks],
        "summary": {
            status: sum(check.status == status for check in checks)
            for status in ("PASS", "WARN", "FAIL")
        },
    }
    destination.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    for check in checks:
        print(f"[{check.status}] {check.name}: {check.detail}")
    print(f"Report: {destination}")

    failed = any(check.status == "FAIL" for check in checks)
    warned = any(check.status == "WARN" for check in checks)
    if failed or (args.strict and warned):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
