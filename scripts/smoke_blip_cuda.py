from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common import PROJECT_ROOT, set_seed
from src.models.blip_lora import create_blip_model, parameter_statistics


def main() -> None:
    if not torch.cuda.is_available():
        raise SystemExit("CUDA is required for this smoke test.")

    set_seed(42)
    device = torch.device("cuda")
    image_path = PROJECT_ROOT / "data" / "flickr30k_images" / "1000092795.jpg"
    with Image.open(image_path) as source:
        image = source.convert("RGB")

    model, processor = create_blip_model(
        "Salesforce/blip-image-captioning-base",
        train_lora=True,
        lora_rank=8,
        lora_alpha=16,
        freeze_vision=True,
        gradient_checkpointing=False,
        torch_dtype=torch.float16,
    )
    model.to(device)
    stats = parameter_statistics(model)
    print(json.dumps(stats, indent=2))

    caption = "two men are standing together outside"
    encoded = processor(
        images=[image],
        text=[caption],
        padding=True,
        truncation=True,
        max_length=40,
        return_tensors="pt",
    )
    labels = encoded["input_ids"].clone()
    labels[labels == processor.tokenizer.pad_token_id] = -100
    batch = {
        key: value.to(device)
        for key, value in encoded.items()
        if isinstance(value, torch.Tensor)
    }
    batch["pixel_values"] = batch["pixel_values"].to(dtype=torch.float16)
    batch["labels"] = labels.to(device)

    optimizer = torch.optim.AdamW(
        [parameter for parameter in model.parameters() if parameter.requires_grad],
        lr=1e-4,
    )
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    model.train()
    with torch.autocast("cuda", dtype=torch.float16):
        output = model(**batch)
    output.loss.backward()
    optimizer.step()
    optimizer.zero_grad(set_to_none=True)
    elapsed = time.perf_counter() - started

    model.eval()
    with torch.inference_mode():
        generated = model.generate(
            pixel_values=batch["pixel_values"],
            max_length=30,
            num_beams=2,
        )
    generated_caption = processor.batch_decode(
        generated, skip_special_tokens=True
    )[0].strip()
    result = {
        "loss": float(output.loss.item()),
        "generated_caption": generated_caption,
        "elapsed_seconds": round(elapsed, 3),
        "peak_gpu_memory_mb": round(
            torch.cuda.max_memory_allocated() / 1024**2, 2
        ),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not torch.isfinite(output.loss):
        raise RuntimeError("Smoke loss is not finite.")
    if not generated_caption:
        raise RuntimeError("BLIP generated an empty caption.")


if __name__ == "__main__":
    main()
