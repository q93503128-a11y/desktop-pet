$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCommand) {
    throw "Python 3.11 이상이 필요합니다. 설치를 마친 뒤 다시 실행해 주세요."
}
if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv sync --project $projectRoot --python "3.11"
} else {
    $venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path $venvPython)) {
        & $pythonCommand.Source -m venv (Join-Path $projectRoot ".venv")
    }
    & $venvPython -m pip install -r (Join-Path $projectRoot "requirements.txt")
}
