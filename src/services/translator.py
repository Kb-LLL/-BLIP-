from __future__ import annotations

import re

import torch

from src.common import resolve_local_model_path


class ChineseTranslator:
    def __init__(
        self,
        model_name: str = "Helsinki-NLP/opus-mt-en-zh",
        device: str = "cpu",
    ) -> None:
        self.model_name = model_name
        self.device = torch.device(device)
        self.model = None
        self.tokenizer = None
        self.converter = None

    def load(self) -> None:
        if self.model is not None:
            return
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        model_path = resolve_local_model_path(self.model_name)
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            local_files_only=True,
        )
        self.model = AutoModelForSeq2SeqLM.from_pretrained(
            model_path,
            local_files_only=True,
        )
        self.model.to(self.device).eval()
        try:
            from opencc import OpenCC

            self.converter = OpenCC("t2s")
        except ImportError:
            self.converter = None

    def translate(self, text: str) -> str:
        if not text.strip():
            return ""
        self.load()
        encoded = self.tokenizer(
            [text],
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=128,
        ).to(self.device)
        with torch.inference_mode():
            output = self.model.generate(**encoded, max_new_tokens=80, num_beams=4)
        translated = self.tokenizer.batch_decode(
            output, skip_special_tokens=True
        )[0].strip()
        if self.converter is not None:
            translated = self.converter.convert(translated)
        translated = re.sub(r"\s+", "", translated)
        translated = (
            translated.replace(",", "，")
            .replace("!", "！")
            .replace("?", "？")
        )
        if translated and translated[-1] not in "。！？":
            translated += "。"
        return translated
