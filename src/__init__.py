"""BLIP vision assistant package."""

import os
from pathlib import Path


_PROJECT_ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("HF_HOME", str(_PROJECT_ROOT / "models" / "huggingface"))
os.environ.setdefault(
    "SENTENCE_TRANSFORMERS_HOME",
    str(_PROJECT_ROOT / "models" / "sentence_transformers"),
)
os.environ.setdefault("TTS_HOME", str(_PROJECT_ROOT / "models" / "coqui"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(_PROJECT_ROOT / "outputs" / "numba_cache"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
for _proxy_name in (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "GIT_HTTP_PROXY",
    "GIT_HTTPS_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
):
    if os.environ.get(_proxy_name) == "http://127.0.0.1:9":
        os.environ.pop(_proxy_name, None)

__version__ = "1.0.0"
