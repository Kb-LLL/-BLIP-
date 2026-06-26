$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

$PostPidPath = Join-Path $Root "outputs\logs\post_train.pid"
if (-not (Test-Path -LiteralPath $PostPidPath)) {
    throw "Post-training evaluation PID file not found."
}

$PostPid = [int](Get-Content -LiteralPath $PostPidPath)
while (Get-Process -Id $PostPid -ErrorAction SilentlyContinue) {
    Start-Sleep -Seconds 30
}

foreach ($Name in @("base_metrics.json", "finetuned_metrics.json")) {
    $Path = Join-Path $Root "outputs\evaluation\$Name"
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Required evaluation result is missing: $Path"
    }
}

$LargeMetrics = Join-Path $Root "outputs\evaluation\large_metrics.json"
if (-not (Test-Path -LiteralPath $LargeMetrics)) {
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
    if (-not $LargeWeights) {
        throw "BLIP Large cache is incomplete."
    }

    & $Python -m src.evaluation.evaluate `
        --preset large `
        --batch-size 1 `
        --resume
    if ($LASTEXITCODE -ne 0) {
        throw "BLIP Large evaluation failed with exit code $LASTEXITCODE."
    }
}

$TtsPidPath = Join-Path $Root "outputs\logs\tts_after_train.pid"
if (Test-Path -LiteralPath $TtsPidPath) {
    $TtsPid = [int](Get-Content -LiteralPath $TtsPidPath)
    while (Get-Process -Id $TtsPid -ErrorAction SilentlyContinue) {
        Start-Sleep -Seconds 15
    }
}

& $Python -m src.evaluation.visualize
if ($LASTEXITCODE -ne 0) {
    throw "Experiment figure generation failed."
}

& $Python scripts/update_course_results.py
if ($LASTEXITCODE -ne 0) {
    throw "Course report update failed."
}

& $Python scripts/build_course_materials.py
if ($LASTEXITCODE -ne 0) {
    throw "Course material generation failed."
}

& $Python scripts/project_acceptance.py
if ($LASTEXITCODE -ne 0) {
    throw "Project acceptance found a required failure."
}

& $Python scripts/build_submission.py --include-predictions
if ($LASTEXITCODE -ne 0) {
    throw "Submission package generation failed."
}

Write-Output "Final evaluation, materials, acceptance, and package completed."
