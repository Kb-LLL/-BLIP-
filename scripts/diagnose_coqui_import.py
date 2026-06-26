from __future__ import annotations

import faulthandler
import os
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(ROOT / "outputs" / "numba_cache"))
diagnostic_temp = ROOT / "outputs" / "tts_temp"
diagnostic_temp.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(diagnostic_temp)
os.environ["TMP"] = str(diagnostic_temp)
tempfile.tempdir = str(diagnostic_temp)
faulthandler.enable()
faulthandler.dump_traceback_later(15, repeat=True)

started = time.perf_counter()
from TTS.api import TTS  # noqa: E402, F401

faulthandler.cancel_dump_traceback_later()
print(f"Coqui import completed in {time.perf_counter() - started:.2f}s")
