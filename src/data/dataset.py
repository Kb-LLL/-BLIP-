from __future__ import annotations

import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Callable

import pandas as pd
from PIL import Image, ImageEnhance, ImageOps
from torch.utils.data import Dataset


class CaptionAugment:
    """Light PIL augmentation applied before the canonical BLIP processor."""

    def __init__(self, seed: int = 42) -> None:
        self.random = random.Random(seed)

    def __call__(self, image: Image.Image) -> Image.Image:
        image = image.convert("RGB")
        width, height = image.size
        scale = self.random.uniform(0.85, 1.0)
        crop_width = max(1, int(width * scale))
        crop_height = max(1, int(height * scale))
        left = self.random.randint(0, max(0, width - crop_width))
        top = self.random.randint(0, max(0, height - crop_height))
        image = image.crop((left, top, left + crop_width, top + crop_height))
        if self.random.random() < 0.5:
            image = ImageOps.mirror(image)
        image = ImageEnhance.Brightness(image).enhance(
            self.random.uniform(0.9, 1.1)
        )
        image = ImageEnhance.Contrast(image).enhance(
            self.random.uniform(0.9, 1.1)
        )
        image = ImageEnhance.Color(image).enhance(self.random.uniform(0.9, 1.1))
        return image


class Flickr30kCaptionDataset(Dataset):
    """One image per item, rotating through its five captions by epoch."""

    def __init__(
        self,
        manifest_path: str | Path,
        transform: Callable[[Image.Image], Image.Image] | None = None,
    ) -> None:
        frame = pd.read_csv(manifest_path)
        grouped: dict[str, list[str]] = defaultdict(list)
        paths: dict[str, str] = {}
        for row in frame.itertuples(index=False):
            grouped[row.image_name].append(str(row.caption))
            paths[row.image_name] = str(row.image_path)
        self.items = [
            (name, paths[name], grouped[name]) for name in sorted(grouped.keys())
        ]
        self.transform = transform
        self.epoch = 0

    def set_epoch(self, epoch: int) -> None:
        self.epoch = epoch

    def __len__(self) -> int:
        return len(self.items)

    def __getitem__(self, index: int) -> dict:
        image_name, image_path, captions = self.items[index]
        with Image.open(image_path) as source:
            image = source.convert("RGB")
        if self.transform is not None:
            image = self.transform(image)
        caption = captions[(self.epoch + index) % len(captions)]
        return {
            "image": image,
            "caption": caption,
            "image_name": image_name,
            "references": captions,
        }


class BlipCaptionCollator:
    def __init__(self, processor, max_length: int = 40) -> None:
        self.processor = processor
        self.max_length = max_length

    def __call__(self, samples: list[dict]) -> dict:
        images = [sample["image"] for sample in samples]
        captions = [sample["caption"] for sample in samples]
        encoded = self.processor(
            images=images,
            text=captions,
            padding=True,
            truncation=True,
            max_length=self.max_length,
            return_tensors="pt",
        )
        labels = encoded["input_ids"].clone()
        labels[labels == self.processor.tokenizer.pad_token_id] = -100
        encoded["labels"] = labels
        encoded["image_names"] = [sample["image_name"] for sample in samples]
        encoded["references"] = [sample["references"] for sample in samples]
        return encoded

