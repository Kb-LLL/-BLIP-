from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Iterator

import pandas as pd
import torch
from PIL import Image
from tqdm import tqdm

from src.common import project_path, write_json
from src.evaluation.metrics import compute_caption_metrics
from src.models.blip_lora import (
    create_blip_model,
    parameter_statistics,
    resolve_device,
)


MODEL_PRESETS = {
    "base": ("Salesforce/blip-image-captioning-base", None),
    "finetuned": (
        "Salesforce/blip-image-captioning-base",
        "outputs/training/best_adapter",
    ),
    "large": ("Salesforce/blip-image-captioning-large", None),
}


def _batched(items: list[str], batch_size: int) -> Iterator[list[str]]:
    for start in range(0, len(items), batch_size):
        yield items[start : start + batch_size]


def _write_predictions(path: Path, rows: list[dict]) -> None:
    temporary = path.with_suffix(".tmp.csv")
    frame = pd.DataFrame(rows)
    frame.to_csv(temporary, index=False, encoding="utf-8-sig")
    try:
        temporary.replace(path)
    except PermissionError:
        # Some managed Windows workspaces deny atomic rename while allowing
        # normal file writes. Preserve checkpointing instead of failing the run.
        frame.to_csv(path, index=False, encoding="utf-8-sig")
        try:
            temporary.unlink()
        except PermissionError:
            pass


def evaluate(
    preset: str,
    manifest: str | Path = "outputs/data/test.csv",
    output_dir: str | Path = "outputs/evaluation",
    max_samples: int | None = None,
    num_beams: int = 4,
    batch_size: int = 4,
    device_name: str = "auto",
    resume: bool = False,
    checkpoint_every: int = 25,
) -> dict:
    if preset not in MODEL_PRESETS:
        raise ValueError(f"Unknown preset: {preset}")
    if batch_size < 1:
        raise ValueError("batch_size must be at least 1.")
    model_name, adapter_path = MODEL_PRESETS[preset]
    if adapter_path and not project_path(adapter_path).exists():
        raise FileNotFoundError(
            "Fine-tuned adapter missing. Run training before finetuned evaluation."
        )

    destination = project_path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    predictions_path = destination / f"{preset}_predictions.csv"

    device = resolve_device(device_name)
    dtype = torch.float16 if device.type == "cuda" else torch.float32
    model, processor = create_blip_model(
        model_name,
        adapter_path=project_path(adapter_path) if adapter_path else None,
        torch_dtype=dtype,
    )
    model.to(device).eval()

    frame = pd.read_csv(project_path(manifest))
    grouped = frame.groupby("image_name", sort=True)
    names = list(grouped.groups.keys())
    if max_samples:
        names = names[:max_samples]

    rows_by_name: dict[str, dict] = {}
    if resume and predictions_path.exists():
        previous = pd.read_csv(predictions_path)
        if "image_name" in previous.columns:
            rows_by_name = {
                str(row["image_name"]): row.to_dict()
                for _, row in previous.iterrows()
                if str(row["image_name"]) in grouped.groups
            }

    pending_names = [name for name in names if name not in rows_by_name]
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats()

    with torch.inference_mode():
        batches = list(_batched(pending_names, batch_size))
        progress = tqdm(batches, desc=f"Evaluating {preset}", unit="batch")
        for batch_index, batch_names in enumerate(progress, start=1):
            images = []
            groups = []
            for image_name in batch_names:
                group = grouped.get_group(image_name)
                groups.append(group)
                image_path = group.iloc[0]["image_path"]
                with Image.open(image_path) as source:
                    images.append(source.convert("RGB"))

            encoded = processor(images=images, return_tensors="pt")
            pixel_values = encoded["pixel_values"].to(device=device, dtype=dtype)
            if device.type == "cuda":
                torch.cuda.synchronize()
            started = time.perf_counter()
            generated = model.generate(
                pixel_values=pixel_values,
                max_length=40,
                num_beams=num_beams,
            )
            if device.type == "cuda":
                torch.cuda.synchronize()
            elapsed = time.perf_counter() - started
            captions = processor.batch_decode(generated, skip_special_tokens=True)
            per_image_seconds = elapsed / len(batch_names)
            for image_name, group, caption in zip(batch_names, groups, captions):
                refs = group.sort_values("caption_number")["caption"].tolist()
                rows_by_name[image_name] = {
                    "image_name": image_name,
                    "prediction": caption.strip(),
                    "references": json.dumps(refs, ensure_ascii=False),
                    "inference_seconds": per_image_seconds,
                    "batch_size": len(batch_names),
                    "num_beams": num_beams,
                }
            if checkpoint_every and (
                batch_index % checkpoint_every == 0
                or batch_index == len(batches)
            ):
                checkpoint_rows = [
                    rows_by_name[name]
                    for name in names
                    if name in rows_by_name
                ]
                _write_predictions(predictions_path, checkpoint_rows)

    rows = [rows_by_name[name] for name in names if name in rows_by_name]
    hypotheses = [str(row["prediction"]) for row in rows]
    references = [
        json.loads(str(row["references"]))
        if isinstance(row["references"], str)
        else list(row["references"])
        for row in rows
    ]
    timings = [float(row["inference_seconds"]) for row in rows]

    metrics = compute_caption_metrics(hypotheses, references)
    metrics.update(parameter_statistics(model))
    metrics.update(
        {
            "preset": preset,
            "model_name": model_name,
            "samples": len(rows),
            "num_beams": num_beams,
            "batch_size": batch_size,
            "average_inference_seconds": sum(timings) / max(len(timings), 1),
            "peak_gpu_memory_mb": (
                torch.cuda.max_memory_allocated() / 1024**2
                if device.type == "cuda"
                else 0.0
            ),
        }
    )
    _write_predictions(predictions_path, rows)
    write_json(destination / f"{preset}_metrics.json", metrics)
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate BLIP caption models")
    parser.add_argument("--preset", choices=MODEL_PRESETS, required=True)
    parser.add_argument("--manifest", default="outputs/data/test.csv")
    parser.add_argument("--output-dir", default="outputs/evaluation")
    parser.add_argument("--max-samples", type=int)
    parser.add_argument("--num-beams", type=int, default=4)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--checkpoint-every", type=int, default=25)
    args = parser.parse_args()
    result = evaluate(
        preset=args.preset,
        manifest=args.manifest,
        output_dir=args.output_dir,
        max_samples=args.max_samples,
        num_beams=args.num_beams,
        batch_size=args.batch_size,
        device_name=args.device,
        resume=args.resume,
        checkpoint_every=args.checkpoint_every,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
