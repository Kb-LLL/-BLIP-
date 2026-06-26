from __future__ import annotations

import platform
import sys

import torch


def main() -> None:
    print(f"Python: {sys.version.split()[0]}")
    print(f"Platform: {platform.platform()}")
    print(f"PyTorch: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    if not torch.cuda.is_available():
        raise SystemExit(
            "CUDA is unavailable. Re-run scripts/setup_cuda.ps1 and check the NVIDIA driver."
        )
    properties = torch.cuda.get_device_properties(0)
    print(f"GPU: {properties.name}")
    print(f"VRAM: {properties.total_memory / 1024**3:.1f} GB")
    print(f"CUDA runtime: {torch.version.cuda}")


if __name__ == "__main__":
    main()

