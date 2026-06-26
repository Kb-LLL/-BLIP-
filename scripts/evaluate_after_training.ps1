$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

$TrainPidPath = Join-Path $Root "outputs\logs\full_train.pid"
if (-not (Test-Path -LiteralPath $TrainPidPath)) {
    throw "Training PID file not found: $TrainPidPath"
}

$TrainPid = [int](Get-Content -LiteralPath $TrainPidPath)
while (Get-Process -Id $TrainPid -ErrorAction SilentlyContinue) {
    Start-Sleep -Seconds 30
}

$Summary = Join-Path $Root "outputs\training\training_summary.json"
if (-not (Test-Path -LiteralPath $Summary)) {
    throw "Training stopped without producing training_summary.json."
}

& $Python -m src.evaluation.evaluate `
    --preset base `
    --batch-size 4 `
    --resume
if ($LASTEXITCODE -ne 0) {
    throw "BLIP Base evaluation failed with exit code $LASTEXITCODE."
}

& $Python -m src.evaluation.evaluate `
    --preset finetuned `
    --batch-size 4 `
    --resume
if ($LASTEXITCODE -ne 0) {
    throw "Fine-tuned BLIP evaluation failed with exit code $LASTEXITCODE."
}

$LargeCache = Join-Path $Root "models\huggingface\hub\models--Salesforce--blip-image-captioning-large"
$LargeWeights = Get-ChildItem `
    -Path (Join-Path $LargeCache "snapshots") `
    -Recurse `
    -File `
    -ErrorAction SilentlyContinue |
    Where-Object {
        $_.Name -in @("model.safetensors", "pytorch_model.bin") -and
        $_.Length -gt 100MB
    } |
    Select-Object -First 1

if ($LargeWeights) {
    & $Python -m src.evaluation.evaluate `
        --preset large `
        --batch-size 1 `
        --resume
    if ($LASTEXITCODE -ne 0) {
        throw "BLIP Large evaluation failed with exit code $LASTEXITCODE."
    }
}
else {
    Write-Warning "BLIP Large cache is incomplete; skipping Large evaluation."
}

& $Python -m src.evaluation.visualize
if ($LASTEXITCODE -ne 0) {
    throw "Experiment figure generation failed with exit code $LASTEXITCODE."
}

& $Python scripts/update_course_results.py
if ($LASTEXITCODE -ne 0) {
    throw "Course report result update failed with exit code $LASTEXITCODE."
}

& $Python scripts/build_course_materials.py
if ($LASTEXITCODE -ne 0) {
    throw "Course material generation failed with exit code $LASTEXITCODE."
}

Write-Output "Post-training evaluation completed."
