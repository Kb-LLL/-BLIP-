from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.common import resolve_local_model_path


MODELS = [
    "Salesforce/blip-image-captioning-base",
    "Salesforce/blip-image-captioning-large",
    "Helsinki-NLP/opus-mt-en-zh",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
]


def main() -> None:
    missing = []
    for model_name in MODELS:
        resolved = Path(resolve_local_model_path(model_name))
        exists = resolved.exists()
        status = "OK" if exists else "MISSING"
        print(f"[{status}] {model_name}")
        print(f"       -> {resolved}")
        if not exists:
            missing.append(model_name)
    if missing:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
