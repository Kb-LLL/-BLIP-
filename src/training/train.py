from __future__ import annotations

import argparse
import json
import math
import shutil
import time
from pathlib import Path
from typing import Any

import pandas as pd
import torch
from torch.optim import AdamW
from torch.utils.data import DataLoader, Subset
from tqdm import tqdm
from transformers import get_cosine_schedule_with_warmup

from src.common import load_yaml, project_path, set_seed, write_json
from src.data.dataset import (
    BlipCaptionCollator,
    CaptionAugment,
    Flickr30kCaptionDataset,
)
from src.evaluation.metrics import compute_caption_metrics
from src.models.blip_lora import create_blip_model, parameter_statistics


def _to_device(batch: dict, device: torch.device) -> dict:
    return {
        key: value.to(device)
        for key, value in batch.items()
        if isinstance(value, torch.Tensor)
    }


def _token_accuracy(logits: torch.Tensor, labels: torch.Tensor) -> tuple[int, int]:
    predictions = logits.argmax(dim=-1)
    if predictions.shape[1] != labels.shape[1]:
        length = min(predictions.shape[1], labels.shape[1])
        predictions = predictions[:, :length]
        labels = labels[:, :length]
    mask = labels.ne(-100)
    correct = predictions.eq(labels).logical_and(mask).sum().item()
    return int(correct), int(mask.sum().item())


@torch.no_grad()
def validate(model, loader, device, use_amp: bool) -> dict[str, float]:
    model.eval()
    loss_sum = 0.0
    correct = 0
    tokens = 0
    batches = 0
    for raw_batch in tqdm(loader, desc="Validation", leave=False):
        batch = _to_device(raw_batch, device)
        with torch.autocast(
            device_type=device.type,
            dtype=torch.float16,
            enabled=use_amp,
        ):
            outputs = model(
                pixel_values=batch["pixel_values"],
                input_ids=batch["input_ids"],
                attention_mask=batch.get("attention_mask"),
                labels=batch["labels"],
            )
        loss_sum += float(outputs.loss.item())
        batch_correct, batch_tokens = _token_accuracy(outputs.logits, batch["labels"])
        correct += batch_correct
        tokens += batch_tokens
        batches += 1
    return {
        "val_loss": loss_sum / max(batches, 1),
        "val_token_accuracy": correct / max(tokens, 1),
    }


@torch.no_grad()
def generation_metrics(
    model,
    dataset,
    processor,
    device: torch.device,
    max_samples: int,
    max_length: int,
    num_beams: int,
    batch_size: int = 4,
) -> dict[str, float]:
    model.eval()
    hypotheses: list[str] = []
    references: list[list[str]] = []
    sample_count = min(len(dataset), max_samples)
    starts = range(0, sample_count, batch_size)
    for start in tqdm(
        starts,
        total=math.ceil(sample_count / batch_size),
        desc="Caption metrics",
        unit="batch",
        leave=False,
    ):
        samples = [
            dataset[index]
            for index in range(start, min(start + batch_size, sample_count))
        ]
        encoded = processor(
            images=[sample["image"] for sample in samples],
            return_tensors="pt",
        )
        pixel_values = encoded["pixel_values"].to(device)
        generated = model.generate(
            pixel_values=pixel_values,
            max_length=max_length,
            num_beams=num_beams,
        )
        hypotheses.extend(
            caption.strip()
            for caption in processor.batch_decode(
                generated,
                skip_special_tokens=True,
            )
        )
        references.extend(sample["references"] for sample in samples)
    return compute_caption_metrics(hypotheses, references)


def _save_adapter(model, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(destination, safe_serialization=True)


def _trailing_stale_epochs(history: list[dict]) -> int:
    if not history:
        return 0
    best_index = min(
        range(len(history)),
        key=lambda index: float(history[index]["val_loss"]),
    )
    return len(history) - best_index - 1


def train(config: dict[str, Any]) -> dict:
    seed = int(config.get("seed", 42))
    set_seed(seed)
    data_config = config["data"]
    model_config = config["model"]
    training_config = config["training"]
    output_dir = project_path(training_config["output_dir"])
    output_dir.mkdir(parents=True, exist_ok=True)

    train_manifest = project_path(data_config["output_dir"]) / "train.csv"
    val_manifest = project_path(data_config["output_dir"]) / "val.csv"
    if not train_manifest.exists() or not val_manifest.exists():
        raise FileNotFoundError(
            "Prepared manifests are missing. Run `python -m src.data.prepare` first."
        )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type != "cuda":
        print("WARNING: CUDA is unavailable; BLIP training will be very slow.")
    use_amp = device.type == "cuda" and training_config["mixed_precision"] == "fp16"

    resume_path = training_config.get("resume_from")
    adapter_path = None
    if resume_path:
        adapter_path = project_path(resume_path)
    model, processor = create_blip_model(
        model_name=model_config["name"],
        adapter_path=adapter_path,
        train_lora=True,
        lora_rank=int(model_config["lora_rank"]),
        lora_alpha=int(model_config["lora_alpha"]),
        lora_dropout=float(model_config["lora_dropout"]),
        freeze_vision=bool(model_config["freeze_vision"]),
        gradient_checkpointing=bool(model_config["gradient_checkpointing"]),
    )
    model.to(device)
    stats = parameter_statistics(model)
    write_json(output_dir / "parameter_stats.json", stats)
    print(json.dumps(stats, indent=2))

    train_dataset = Flickr30kCaptionDataset(
        train_manifest, transform=CaptionAugment(seed)
    )
    val_dataset = Flickr30kCaptionDataset(val_manifest)
    train_limit = training_config.get("max_train_samples")
    val_limit = training_config.get("max_val_samples")
    train_view = (
        Subset(train_dataset, range(min(int(train_limit), len(train_dataset))))
        if train_limit
        else train_dataset
    )
    val_view = (
        Subset(val_dataset, range(min(int(val_limit), len(val_dataset))))
        if val_limit
        else val_dataset
    )
    collator = BlipCaptionCollator(processor, int(model_config["max_length"]))

    optimizer = AdamW(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=float(training_config["learning_rate"]),
        weight_decay=float(training_config["weight_decay"]),
    )
    updates_per_epoch = math.ceil(
        len(train_view)
        / int(training_config["batch_size"])
        / int(training_config["gradient_accumulation_steps"])
    )
    total_updates = updates_per_epoch * int(training_config["epochs"])
    scheduler = get_cosine_schedule_with_warmup(
        optimizer,
        num_warmup_steps=int(total_updates * float(training_config["warmup_ratio"])),
        num_training_steps=total_updates,
    )
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    start_epoch = 0
    history: list[dict] = []
    state_path = (
        project_path(resume_path).parent / "trainer_state.pt"
        if resume_path
        else None
    )
    if state_path and state_path.exists():
        state = torch.load(state_path, map_location="cpu", weights_only=False)
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        scaler.load_state_dict(state["scaler"])
        start_epoch = int(state["epoch"]) + 1
        history = state.get("history", [])

    best_loss = min((row["val_loss"] for row in history), default=float("inf"))
    stale_epochs = _trailing_stale_epochs(history)
    accumulation = int(training_config["gradient_accumulation_steps"])

    for epoch in range(start_epoch, int(training_config["epochs"])):
        train_dataset.set_epoch(epoch)
        train_loader = DataLoader(
            train_view,
            batch_size=int(training_config["batch_size"]),
            shuffle=True,
            num_workers=int(training_config["num_workers"]),
            pin_memory=device.type == "cuda",
            collate_fn=collator,
        )
        val_loader = DataLoader(
            val_view,
            batch_size=int(training_config["batch_size"]),
            shuffle=False,
            num_workers=int(training_config["num_workers"]),
            pin_memory=device.type == "cuda",
            collate_fn=collator,
        )

        model.train()
        optimizer.zero_grad(set_to_none=True)
        loss_sum = 0.0
        correct = 0
        tokens = 0
        started = time.perf_counter()
        progress = tqdm(train_loader, desc=f"Epoch {epoch + 1}")
        for step, raw_batch in enumerate(progress):
            batch = _to_device(raw_batch, device)
            with torch.autocast(
                device_type=device.type,
                dtype=torch.float16,
                enabled=use_amp,
            ):
                outputs = model(
                    pixel_values=batch["pixel_values"],
                    input_ids=batch["input_ids"],
                    attention_mask=batch.get("attention_mask"),
                    labels=batch["labels"],
                )
                loss = outputs.loss / accumulation
            scaler.scale(loss).backward()
            if (step + 1) % accumulation == 0 or step + 1 == len(train_loader):
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(
                    model.parameters(), float(training_config["max_grad_norm"])
                )
                scaler.step(optimizer)
                scaler.update()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

            loss_sum += float(outputs.loss.item())
            batch_correct, batch_tokens = _token_accuracy(
                outputs.logits.detach(), batch["labels"]
            )
            correct += batch_correct
            tokens += batch_tokens
            progress.set_postfix(loss=f"{outputs.loss.item():.4f}")

        row = {
            "epoch": epoch + 1,
            "train_loss": loss_sum / max(len(train_loader), 1),
            "train_token_accuracy": correct / max(tokens, 1),
            "learning_rate": scheduler.get_last_lr()[0],
            "epoch_seconds": round(time.perf_counter() - started, 2),
        }
        row.update(validate(model, val_loader, device, use_amp))
        row.update(
            generation_metrics(
                model,
                val_dataset,
                processor,
                device,
                int(training_config["metric_samples"]),
                int(model_config["max_length"]),
                int(model_config["num_beams"]),
                int(training_config["batch_size"]),
            )
        )
        history.append(row)
        pd.DataFrame(history).to_csv(output_dir / "history.csv", index=False)

        _save_adapter(model, output_dir / "last_adapter")
        torch.save(
            {
                "epoch": epoch,
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "scaler": scaler.state_dict(),
                "history": history,
            },
            output_dir / "trainer_state.pt",
        )

        if row["val_loss"] < best_loss:
            best_loss = row["val_loss"]
            stale_epochs = 0
            _save_adapter(model, output_dir / "best_adapter")
        else:
            stale_epochs += 1
        print(json.dumps(row, ensure_ascii=False, indent=2))
        if stale_epochs >= int(training_config["patience"]):
            print(f"Early stopping after epoch {epoch + 1}.")
            break

    best_epoch = (
        min(history, key=lambda row: float(row["val_loss"]))["epoch"]
        if history
        else None
    )
    result = {
        "best_val_loss": best_loss,
        "best_epoch": best_epoch,
        "epochs_completed": len(history),
        **stats,
    }
    write_json(output_dir / "training_summary.json", result)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune BLIP Base with LoRA")
    parser.add_argument("--config", default="configs/train.yaml")
    parser.add_argument("--learning-rate", type=float)
    parser.add_argument("--lora-rank", type=int)
    parser.add_argument("--epochs", type=int)
    parser.add_argument("--max-train-samples", type=int)
    parser.add_argument("--max-val-samples", type=int)
    parser.add_argument("--metric-samples", type=int)
    parser.add_argument("--num-workers", type=int)
    parser.add_argument("--output-dir")
    parser.add_argument("--resume-from")
    args = parser.parse_args()
    config = load_yaml(args.config)
    overrides = {
        "learning_rate": args.learning_rate,
        "epochs": args.epochs,
        "max_train_samples": args.max_train_samples,
        "max_val_samples": args.max_val_samples,
        "metric_samples": args.metric_samples,
        "num_workers": args.num_workers,
        "output_dir": args.output_dir,
        "resume_from": args.resume_from,
    }
    for key, value in overrides.items():
        if value is not None:
            config["training"][key] = value
    if args.lora_rank is not None:
        config["model"]["lora_rank"] = args.lora_rank
        config["model"]["lora_alpha"] = args.lora_rank * 2
    train(config)


if __name__ == "__main__":
    main()
