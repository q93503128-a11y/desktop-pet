$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "프로젝트 런타임이 없습니다. 먼저 setup.ps1을 실행해 주세요."
}
Push-Location $projectRoot
try {
    & $python -m desktop_pet.app
} finally {
    Pop-Location
}
