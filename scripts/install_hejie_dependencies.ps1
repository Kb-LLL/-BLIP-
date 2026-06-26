$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython

Remove-Item Env:PIP_NO_INDEX -ErrorAction SilentlyContinue
Remove-Item Env:HTTP_PROXY -ErrorAction SilentlyContinue
Remove-Item Env:HTTPS_PROXY -ErrorAction SilentlyContinue
Remove-Item Env:ALL_PROXY -ErrorAction SilentlyContinue

& $Python -m pip install --upgrade pip setuptools wheel
& $Python -m pip install torch torchvision torchaudio `
    --index-url https://download.pytorch.org/whl/cu128
& $Python -m pip install -r requirements.txt `
    --index-url https://pypi.org/simple

& $Python scripts/verify_environment.py
