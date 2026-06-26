$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
. (Join-Path $PSScriptRoot "common.ps1")
$Python = Get-ProjectPython
Set-ProjectModelCache $Root

$FinalizePidPath = Join-Path $Root "outputs\logs\finalize.pid"
if (-not (Test-Path -LiteralPath $FinalizePidPath)) {
    throw "Finalization PID file not found."
}

$FinalizePid = [int](Get-Content -LiteralPath $FinalizePidPath)
while (Get-Process -Id $FinalizePid -ErrorAction SilentlyContinue) {
    Start-Sleep -Seconds 30
}

foreach ($Name in @(
    "base_metrics.json",
    "finetuned_metrics.json",
    "large_metrics.json"
)) {
    $Path = Join-Path $Root "outputs\evaluation\$Name"
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "Finalization did not produce $Name."
    }
}

$Port = 7860
while (
    Get-NetTCPConnection `
        -LocalPort $Port `
        -State Listen `
        -ErrorAction SilentlyContinue
) {
    $Port += 1
}

$Stdout = Join-Path $Root "outputs\logs\gradio.stdout.log"
$Stderr = Join-Path $Root "outputs\logs\gradio.stderr.log"
$env:BLIP_SERVER_PORT = "$Port"
$Process = Start-Process `
    -FilePath $Python `
    -ArgumentList "app.py" `
    -RedirectStandardOutput $Stdout `
    -RedirectStandardError $Stderr `
    -PassThru `
    -WindowStyle Hidden

Set-Content `
    -LiteralPath "outputs\logs\gradio.pid" `
    -Value $Process.Id `
    -Encoding ascii
Set-Content `
    -LiteralPath "outputs\logs\gradio.url" `
    -Value "http://127.0.0.1:$Port" `
    -Encoding ascii

Start-Sleep -Seconds 5
if (-not (Get-Process -Id $Process.Id -ErrorAction SilentlyContinue)) {
    throw "Gradio exited during startup. See outputs/logs/gradio.stderr.log."
}

Write-Output "Gradio started at http://127.0.0.1:$Port"
