function Get-ProjectPython {
    if ($env:CONDA_DEFAULT_ENV -eq "lxh" -and $env:CONDA_PREFIX) {
        $ActivePython = Join-Path $env:CONDA_PREFIX "python.exe"
        if (Test-Path $ActivePython) {
            return $ActivePython
        }
    }

    $Candidates = @(
        "D:\anaconda3\envs\lxh\python.exe",
        "D:\Anaconda\envs\lxh\python.exe",
        "$env:USERPROFILE\anaconda3\envs\lxh\python.exe",
        "$env:USERPROFILE\miniconda3\envs\lxh\python.exe"
    )
    foreach ($Candidate in $Candidates) {
        if (Test-Path -LiteralPath $Candidate) {
            return $Candidate
        }
    }
    throw "Conda environment 'lxh' was not found."
}

function Set-ProjectModelCache {
    param([string]$ProjectRoot)
    $env:HF_HOME = Join-Path $ProjectRoot "models\huggingface"
    $env:SENTENCE_TRANSFORMERS_HOME = Join-Path $ProjectRoot "models\sentence_transformers"
    $env:TTS_HOME = Join-Path $ProjectRoot "models\coqui"
    $env:USE_TF = "0"
    $env:NUMBA_CACHE_DIR = Join-Path $ProjectRoot "outputs\numba_cache"
    $env:HF_HUB_OFFLINE = "1"
    $env:TRANSFORMERS_OFFLINE = "1"
    foreach ($Name in @(
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "GIT_HTTP_PROXY",
        "GIT_HTTPS_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy"
    )) {
        if ((Get-Item "Env:$Name" -ErrorAction SilentlyContinue).Value -eq "http://127.0.0.1:9") {
            Remove-Item "Env:$Name" -ErrorAction SilentlyContinue
        }
    }
}
