$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

& $Python -m src.evaluation.evaluate --preset base --batch-size 4 --resume
& $Python -m src.evaluation.evaluate --preset finetuned --batch-size 4 --resume
& $Python -m src.evaluation.evaluate --preset large --batch-size 1 --resume
