from __future__ import annotations

import math
import uuid
from pathlib import Path

import numpy as np
import torch
from PIL import Image


def _base_model(model):
    current = model
    if hasattr(current, "get_base_model"):
        current = current.get_base_model()
    if hasattr(current, "base_model") and not hasattr(current, "vision_model"):
        current = current.base_model
    return current


@torch.no_grad()
def create_attention_heatmap(
    model,
    processor,
    image: Image.Image,
    output_dir: str | Path,
    device: torch.device,
) -> str | None:
    try:
        base = _base_model(model)
        vision_model = base.vision_model
        encoded = processor(images=image.convert("RGB"), return_tensors="pt")
        pixel_values = encoded["pixel_values"].to(device)
        if device.type == "cuda":
            pixel_values = pixel_values.to(dtype=torch.float16)
        output = vision_model(pixel_values=pixel_values, output_attentions=True)
        attention = output.attentions[-1][0, :, 0, 1:].mean(dim=0).float().cpu()
        side = int(math.sqrt(attention.numel()))
        if side * side != attention.numel():
            return None
        grid = attention.reshape(side, side).numpy()
        grid = (grid - grid.min()) / max(float(grid.max() - grid.min()), 1e-8)
        heat = Image.fromarray(np.uint8(grid * 255), mode="L").resize(
            image.size, Image.Resampling.BICUBIC
        )
        try:
            from matplotlib import colormaps

            colored = np.uint8(colormaps["jet"](np.asarray(heat) / 255.0)[:, :, :3] * 255)
            overlay = Image.blend(
                image.convert("RGB"), Image.fromarray(colored), alpha=0.38
            )
        except Exception:
            overlay = Image.blend(
                image.convert("RGB"), Image.merge("RGB", (heat, heat, heat)), 0.38
            )
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / f"attention_{uuid.uuid4().hex}.jpg"
        overlay.save(path, quality=92)
        return str(path)
    except Exception:
        return None

