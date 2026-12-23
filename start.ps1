$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "未找到 .venv 虚拟环境，请先执行：python -m venv .venv ; .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt"
    exit 1
}

$TmpDir = Join-Path $Root "backend\data\tmp"
New-Item -ItemType Directory -Force -Path $TmpDir | Out-Null

$env:TMP = $TmpDir
$env:TEMP = $TmpDir
$env:PYTHONPATH = Join-Path $Root "backend"

Write-Host "Starting 名书 · DocBatch at http://127.0.0.1:8010 ..."
& $PythonExe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
