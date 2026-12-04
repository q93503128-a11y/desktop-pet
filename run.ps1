$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonw = Join-Path $projectRoot ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) {
    throw "프로젝트 런타임이 없습니다. 먼저 setup.ps1을 실행해 주세요."
}
Start-Process -FilePath $pythonw -ArgumentList (Join-Path $projectRoot "run.py") -WorkingDirectory $projectRoot -WindowStyle Hidden | Out-Null
