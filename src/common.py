from __future__ import annotations

import json
import os
import random
from pathlib import Path
from typing import Any

import numpy as np
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_MODEL_ROOT = PROJECT_ROOT / "models"
HF_HOME = LOCAL_MODEL_ROOT / "huggingface"
os.environ.setdefault("HF_HOME", str(PROJECT_ROOT / "models" / "huggingface"))
os.environ.setdefault(
    "SENTENCE_TRANSFORMERS_HOME",
    str(PROJECT_ROOT / "models" / "sentence_transformers"),
)
os.environ.setdefault("TTS_HOME", str(PROJECT_ROOT / "models" / "coqui"))
os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("NUMBA_CACHE_DIR", str(PROJECT_ROOT / "outputs" / "numba_cache"))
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


def project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def _looks_like_transformers_model(path: Path) -> bool:
    return (
        path.is_dir()
        and (path / "config.json").exists()
        and any(
            (path / filename).exists()
            for filename in (
                "model.safetensors",
                "pytorch_model.bin",
                "tf_model.h5",
                "flax_model.msgpack",
            )
        )
    )


def resolve_local_model_path(model_name: str | Path) -> str:
    """Resolve a Hugging Face repo id to a local directory when possible.

    The app is meant to run offline during demos. Keeping human-readable repo ids
    in YAML is convenient, but from_pretrained should receive a local path when
    the model already exists under ./models.
    """
    raw = str(model_name)
    direct = Path(raw)
    if direct.exists():
        return str(direct.resolve())

    project_relative = project_path(raw)
    if project_relative.exists():
        return str(project_relative.resolve())

    if "/" not in raw:
        candidate = LOCAL_MODEL_ROOT / raw
        if candidate.exists():
            return str(candidate.resolve())
        return raw

    organization, repository = raw.split("/", 1)
    flat_candidates = [
        LOCAL_MODEL_ROOT / repository,
        LOCAL_MODEL_ROOT / raw.replace("/", "--"),
        LOCAL_MODEL_ROOT / f"models--{organization}--{repository}",
    ]
    for candidate in flat_candidates:
        if _looks_like_transformers_model(candidate) or candidate.exists():
            return str(candidate.resolve())

    snapshot_root = (
        HF_HOME
        / "hub"
        / f"models--{organization}--{repository}"
        / "snapshots"
    )
    if snapshot_root.exists():
        snapshots = sorted(
            (path for path in snapshot_root.iterdir() if path.is_dir()),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        for snapshot in snapshots:
            if _looks_like_transformers_model(snapshot):
                return str(snapshot.resolve())
        for snapshot in snapshots:
            if (snapshot / "config.json").exists():
                return str(snapshot.resolve())

    return raw


def load_yaml(path: str | Path) -> dict[str, Any]:
    with project_path(path).open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def ensure_dir(path: str | Path) -> Path:
    resolved = project_path(path)
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def write_json(path: str | Path, payload: Any) -> None:
    target = project_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as file:
        json.dump(payload, file, ensure_ascii=False, indent=2)
