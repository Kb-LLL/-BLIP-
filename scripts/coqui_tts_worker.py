from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("TTS_HOME", str(ROOT / "models" / "coqui"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(ROOT / "outputs" / "numba_cache"))
worker_temp = ROOT / "outputs" / "tts_temp"
worker_temp.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(worker_temp)
os.environ["TMP"] = str(worker_temp)
tempfile.tempdir = str(worker_temp)


def main() -> None:
    parser = argparse.ArgumentParser(description="Isolated Coqui TTS worker")
    parser.add_argument("--model", required=True)
    text_group = parser.add_mutually_exclusive_group(required=True)
    text_group.add_argument("--text")
    text_group.add_argument("--text-file")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    from TTS.api import TTS

    text = (
        Path(args.text_file).read_text(encoding="utf-8").strip()
        if args.text_file
        else args.text
    )
    if not text:
        raise ValueError("TTS input text must not be empty.")

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    # Coqui's Baker Tacotron2 checkpoint predates PyTorch's weights_only=True
    # default. Keep this compatibility change inside the isolated TTS worker.
    import trainer.io as trainer_io

    if hasattr(trainer_io, "_WEIGHTS_ONLY"):
        trainer_io._WEIGHTS_ONLY = False

    pkuseg_home = ROOT / "models" / "pkuseg"
    pkuseg_home.mkdir(parents=True, exist_ok=True)
    try:
        import spacy_pkuseg.config as pkuseg_config

        pkuseg_config.pkuseg_home = str(pkuseg_home)
    except ImportError:
        pass

    model = TTS(model_name=args.model, progress_bar=False)
    model.to("cpu")
    model.tts_to_file(text=text, file_path=str(output))
    if not output.exists() or output.stat().st_size <= 46:
        raise RuntimeError("Coqui did not create a valid WAV file.")


if __name__ == "__main__":
    main()
