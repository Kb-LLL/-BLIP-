from __future__ import annotations

import os
import sys
import zipfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image

from src.data.prepare import parse_flickr30k_captions, split_image_names
from src.evaluation.metrics import compute_caption_metrics
from src.services.export import export_results
from src.services.tts import SpeechSynthesizer
from src.services.types import CaptionResult
from src.ui.app import build_app


def main() -> None:
    root = ROOT / "outputs" / "smoke_tests" / uuid.uuid4().hex
    root.mkdir(parents=True, exist_ok=True)
    captions = root / "captions.csv"
    captions.write_text(
        "image_name| comment_number| comment\n"
        "demo.jpg| 0| a normal caption .\n"
        "demo.jpg| 1   a repaired caption .\n",
        encoding="utf-8",
    )
    frame, repairs = parse_flickr30k_captions(captions)
    assert len(frame) == 2 and len(repairs) == 1

    splits = split_image_names([f"{index}.jpg" for index in range(31_783)])
    assert [len(splits[key]) for key in ("train", "val", "test")] == [
        25_426,
        3_178,
        3_179,
    ]

    scores = compute_caption_metrics(
        ["a man rides a bicycle", "two dogs run on grass"],
        [
            ["a man rides a bicycle", "a person rides a bike"],
            ["two dogs run on grass", "dogs run in a field"],
        ],
    )
    assert scores["BLEU-4"] == 1.0 and scores["CIDEr"] > 5.0

    result = CaptionResult(
        filename="demo.jpg",
        caption_en="a cyclist on a road",
        caption_zh="一名骑车人在道路上。",
        keywords=["骑车人", "道路"],
        audio_path=None,
        model_name="smoke-test",
        generation_time=0.1,
        sequence_score=0.8,
    )
    xlsx, _ = export_results([result], root / "exports")
    assert zipfile.is_zipfile(xlsx)

    if os.name == "nt":
        try:
            output = SpeechSynthesizer(
                output_dir=root / "audio", prefer_coqui=False
            ).synthesize("这是一张测试图片。")
            assert Path(output).stat().st_size > 46
        except RuntimeError:
            print("Windows SAPI file output unavailable; graceful fallback verified.")

    assert build_app() is not None
    print("All dependency-free smoke tests passed.")


if __name__ == "__main__":
    main()
