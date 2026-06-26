$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")

$Python = Get-ProjectPython
& $Python -m pip install --upgrade pip setuptools wheel
& $Python -m pip install torch torchvision torchaudio `
    --index-url https://download.pytorch.org/whl/cu128
& $Python -m pip install -r requirements.txt

& $Python scripts/verify_environment.py
Write-Host ""
Write-Host "Environment ready. Activate with: conda activate lxh"
