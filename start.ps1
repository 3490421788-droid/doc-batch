$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$CacheDir = Join-Path (Split-Path -Parent $Root) ".cache\tmp"
New-Item -ItemType Directory -Force -Path $CacheDir | Out-Null

$env:TMP = $CacheDir
$env:TEMP = $CacheDir
$env:PYTHONPATH = Join-Path $Root "backend"

Write-Host "Starting 名书 · DocBatch (Skill Pay 主赛道) at http://127.0.0.1:8010 ..."
& (Join-Path $Root ".venv\Scripts\python.exe") -m uvicorn app.main:app --host 127.0.0.1 --port 8010
