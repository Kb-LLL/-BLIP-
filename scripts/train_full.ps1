$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

& $Python -m src.data.prepare
& $Python -m src.training.train --config configs/train.yaml
