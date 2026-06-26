from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HOME", str(ROOT / "models" / "huggingface"))
os.environ.setdefault(
    "SENTENCE_TRANSFORMERS_HOME",
    str(ROOT / "models" / "sentence_transformers"),
)
os.environ.setdefault("TTS_HOME", str(ROOT / "models" / "coqui"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(ROOT / "outputs" / "numba_cache"))
prefetch_temp = ROOT / "outputs" / "model_download_temp"
prefetch_temp.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(prefetch_temp)
os.environ["TMP"] = str(prefetch_temp)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download models before offline demo")
    parser.add_argument("--include-large", action="store_true")
    parser.add_argument("--include-tts", action="store_true")
    args = parser.parse_args()

    from transformers import (
        AutoModelForSeq2SeqLM,
        AutoTokenizer,
        BlipForConditionalGeneration,
        BlipProcessor,
    )

    caption_models = ["Salesforce/blip-image-captioning-base"]
    if args.include_large:
        caption_models.append("Salesforce/blip-image-captioning-large")
    for name in caption_models:
        print(f"Downloading {name}")
        BlipProcessor.from_pretrained(name)
        BlipForConditionalGeneration.from_pretrained(name)

    translation = "Helsinki-NLP/opus-mt-en-zh"
    AutoTokenizer.from_pretrained(translation)
    AutoModelForSeq2SeqLM.from_pretrained(translation)

    from src.services.keywords import ChineseKeywordExtractor

    extractor = ChineseKeywordExtractor()
    extractor.load()
    print(f"Keyword backend ready: {extractor.backend_name}")

    if args.include_tts:
        from TTS.api import TTS

        TTS(
            model_name="tts_models/zh-CN/baker/tacotron2-DDC-GST",
            progress_bar=True,
        )
    print("Model cache is ready.")


if __name__ == "__main__":
    main()
