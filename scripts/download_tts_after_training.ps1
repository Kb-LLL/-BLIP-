$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

$TrainPidPath = Join-Path $Root "outputs\logs\full_train.pid"
if (Test-Path -LiteralPath $TrainPidPath) {
    $TrainPid = [int](Get-Content -LiteralPath $TrainPidPath)
    while (Get-Process -Id $TrainPid -ErrorAction SilentlyContinue) {
        Start-Sleep -Seconds 30
    }
}

$VerifyDir = Join-Path $Root "outputs\tts_verify"
New-Item -ItemType Directory -Path $VerifyDir -Force | Out-Null
$WavPath = Join-Path $VerifyDir "coqui_baker_download_test.wav"
$Mp3Path = Join-Path $VerifyDir "coqui_baker_service_test.mp3"

& $Python scripts/coqui_tts_worker.py `
    --model "tts_models/zh-CN/baker/tacotron2-DDC-GST" `
    --text-file "configs/tts_test_text.txt" `
    --output $WavPath
if ($LASTEXITCODE -ne 0) {
    throw "Coqui Baker model download or WAV synthesis failed."
}

& $Python scripts/verify_tts.py `
    --synthesize `
    --output $Mp3Path
if ($LASTEXITCODE -ne 0) {
    throw "Coqui service MP3 verification failed."
}

Write-Output "Coqui Baker download and synthesis verification completed."
