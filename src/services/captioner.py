from __future__ import annotations

import math
import time
from pathlib import Path

import torch
from PIL import Image

from src.models.blip_lora import create_blip_model, resolve_device


class BlipCaptioner:
    def __init__(
        self,
        model_name: str = "Salesforce/blip-image-captioning-base",
        adapter_path: str | Path | None = None,
        device: str = "auto",
        max_length: int = 40,
        num_beams: int = 4,
    ) -> None:
        self.model_name = model_name
        self.adapter_path = Path(adapter_path) if adapter_path else None
        self.device = resolve_device(device)
        self.max_length = max_length
        self.num_beams = num_beams
        self.model = None
        self.processor = None

    def load(self) -> None:
        if self.model is not None:
            return
        dtype = torch.float16 if self.device.type == "cuda" else torch.float32
        adapter = (
            self.adapter_path
            if self.adapter_path and self.adapter_path.exists()
            else None
        )
        self.model, self.processor = create_blip_model(
            self.model_name,
            adapter_path=adapter,
            torch_dtype=dtype,
        )
        self.model.to(self.device).eval()

    def generate(self, image: Image.Image) -> tuple[str, float | None, float]:
        self.load()
        image = image.convert("RGB")
        encoded = self.processor(images=image, return_tensors="pt")
        pixel_values = encoded["pixel_values"].to(self.device)
        if self.device.type == "cuda":
            pixel_values = pixel_values.to(dtype=torch.float16)
            torch.cuda.synchronize()
        started = time.perf_counter()
        with torch.inference_mode():
            output = self.model.generate(
                pixel_values=pixel_values,
                max_length=self.max_length,
                num_beams=self.num_beams,
                return_dict_in_generate=True,
                output_scores=True,
            )
        if self.device.type == "cuda":
            torch.cuda.synchronize()
        elapsed = time.perf_counter() - started
        caption = self.processor.batch_decode(
            output.sequences, skip_special_tokens=True
        )[0].strip()
        sequence_score = None
        if getattr(output, "sequences_scores", None) is not None:
            sequence_score = float(math.exp(output.sequences_scores[0].item()))
            sequence_score = min(max(sequence_score, 0.0), 1.0)
        return caption, sequence_score, elapsed

    def unload(self) -> None:
        self.model = None
        self.processor = None
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

