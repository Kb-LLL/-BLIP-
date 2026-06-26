from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("TTS_HOME", str(ROOT / "models" / "coqui"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(ROOT / "outputs" / "numba_cache"))
verify_temp = ROOT / "outputs" / "tts_temp"
verify_temp.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(verify_temp)
os.environ["TMP"] = str(verify_temp)
tempfile.tempdir = str(verify_temp)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Coqui TTS integration")
    parser.add_argument("--check-coqui", action="store_true")
    parser.add_argument("--synthesize", action="store_true")
    parser.add_argument(
        "--output",
        default="outputs/tts_verify/coqui_baker_test.mp3",
    )
    parser.add_argument(
        "--text-file",
        help="UTF-8 text file used as speech synthesis input.",
    )
    args = parser.parse_args()

    started = time.perf_counter()
    from src.services.tts import SpeechSynthesizer

    result = {
        "service_import_seconds": round(time.perf_counter() - started, 3),
        "coqui_import_seconds": None,
        "synthesized": False,
        "backend": "not-run",
        "output": None,
    }
    if args.check_coqui and not args.synthesize:
        coqui_started = time.perf_counter()
        from TTS.api import TTS  # noqa: F401

        result["coqui_import_seconds"] = round(
            time.perf_counter() - coqui_started, 3
        )
    if args.synthesize:
        synthesizer = SpeechSynthesizer(
            output_dir=Path(args.output).parent,
            prefer_coqui=True,
        )
        text = "前方是一条城市道路，一名男子正在骑自行车。"
        if args.text_file:
            text = Path(args.text_file).read_text(encoding="utf-8").strip()
        output = synthesizer.synthesize(text)
        result.update(
            {
                "synthesized": True,
                "backend": synthesizer.last_backend,
                "output": output,
            }
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
