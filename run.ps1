param([ValidateSet('streamlit', '--api')][string]$Mode = 'streamlit')

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

$PythonCommand = $null
if ($env:PYTHON_BIN) {
    $PythonCommand = Get-Command $env:PYTHON_BIN -ErrorAction SilentlyContinue
} else {
    foreach ($Candidate in @('python3.14', 'python3.13', 'python3.12', 'python3.11', 'python')) {
        $CandidateCommand = Get-Command $Candidate -ErrorAction SilentlyContinue
        if ($CandidateCommand) {
            & $CandidateCommand.Source -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' *> $null
            if ($LASTEXITCODE -eq 0) {
                $PythonCommand = $CandidateCommand
                break
            }
        }
    }
}
if (-not $PythonCommand) {
    throw 'ActPath needs Python 3.11 or newer. Install Python 3.11+ and make sure it is on PATH, or set PYTHON_BIN.'
}
& $PythonCommand.Source -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' *> $null
if ($LASTEXITCODE -ne 0) { throw 'ActPath needs Python 3.11 or newer. Check PYTHON_BIN.' }
$TargetPythonVersion = & $PythonCommand.Source -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'

$VenvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot '.venv')) {
    $VenvIsUsable = $false
    if (Test-Path -LiteralPath $VenvPython) {
        & $VenvPython -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' *> $null
        if ($LASTEXITCODE -eq 0) {
            $VenvVersion = & $VenvPython -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")'
            $VenvIsUsable = ($VenvVersion -eq $TargetPythonVersion)
        }
    }
    if (-not $VenvIsUsable) { Remove-Item -LiteralPath (Join-Path $PSScriptRoot '.venv') -Recurse -Force }
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    & $PythonCommand.Source -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $VenvPython -c 'import streamlit, relate' *> $null
if ($LASTEXITCODE -ne 0) {
    Remove-Item -LiteralPath (Join-Path $PSScriptRoot '.venv') -Recurse -Force
    & $PythonCommand.Source -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $VenvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if ($Mode -eq '--api') {
    & $VenvPython -c 'import fastapi, uvicorn' *> $null
    if ($LASTEXITCODE -ne 0) {
        & $VenvPython -m pip install -r requirements-api.txt
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    & $VenvPython -m uvicorn api.index:app --reload --port 8000
    exit $LASTEXITCODE
}

& $VenvPython -m streamlit run app.py
exit $LASTEXITCODE
