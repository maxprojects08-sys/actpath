# One command for Windows PowerShell: check Python and Node, create .venv, install the API,
# verify the Relate store, build the web app against the local API, then run both until Ctrl-C.
#
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
#   $env:API_PORT=8120; $env:WEB_PORT=8121; .\setup.ps1
#   .\setup.ps1 -NoStart        # install and verify only
#
# Safe to run again: each step is skipped when its inputs have not changed.
# UNTESTED: written to mirror setup.sh step by step, but it has not been run on Windows yet.
param([switch]$NoStart)

# 'Continue': Windows PowerShell 5.1 turns redirected native stderr into errors under 'Stop'.
# Every native call is checked through $LASTEXITCODE instead, and Fail always throws.
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$Root = $PSScriptRoot

$ApiPort = if ($env:API_PORT) { [int]$env:API_PORT } else { 8100 }
$WebPort = if ($env:WEB_PORT) { [int]$env:WEB_PORT } else { 8101 }
$BindHost = if ($env:HOST) { $env:HOST } else { '127.0.0.1' }

function Step([string]$Text) { Write-Host ''; Write-Host "==> $Text" }
function Fail([string]$Text) { throw "setup.ps1: $Text" }
function Get-TextSha256([string]$Text) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($Text)
    return (($sha.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }) -join '')
}
function Get-FileSha256([string]$Path) { return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant() }
function Test-PortFree([int]$Port) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse($BindHost), $Port)
        $listener.Start()
        return $true
    } catch { return $false } finally { if ($listener) { $listener.Stop() } }
}
function Invoke-Checked([string]$What, [scriptblock]$Block) {
    & $Block
    if ($LASTEXITCODE -ne 0) { Fail "$What failed (exit $LASTEXITCODE)." }
}

# 1. Python 3.12 (3.11+ accepted) and Node 20+ ------------------------------------------------
Step 'Checking Python and Node'
$PythonExe = $null
$Candidates = if ($env:PYTHON_BIN) { @($env:PYTHON_BIN) } else { @('py -3.12', 'python3.12', 'python', 'python3', 'py -3') }
foreach ($Candidate in $Candidates) {
    $Parts = $Candidate.Split(' ')
    $Command = Get-Command $Parts[0] -ErrorAction SilentlyContinue
    if (-not $Command) { continue }
    $Extra = @($Parts | Select-Object -Skip 1)
    $Found = & $Command.Source @Extra -c 'import sys; print(sys.executable) if sys.version_info >= (3, 11) else None' 2>$null
    if ($LASTEXITCODE -eq 0 -and $Found) { $PythonExe = ($Found | Select-Object -First 1).Trim(); break }
}
if (-not $PythonExe) { Fail 'Python 3.12 not found. Install it from https://www.python.org/downloads/ (or: winget install Python.Python.3.12), or set PYTHON_BIN.' }
$PyVersion = (& $PythonExe -c 'import sys; print("%d.%d" % sys.version_info[:2])').Trim()
Write-Host "Python $PyVersion ($PythonExe)"
if ($PyVersion -ne '3.12') { Write-Host "note: setup.ps1 is written for Python 3.12; continuing with $PyVersion." }

if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Fail 'Node.js 20+ not found. Install it from https://nodejs.org/ (or: winget install OpenJS.NodeJS.LTS).' }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { Fail 'npm not found. It ships with Node.js 20+.' }
$NodeMajor = [int](& node -p 'process.versions.node.split(".")[0]')
if ($NodeMajor -lt 20) { Fail "Node $(& node --version) is too old; web/package.json needs Node 20 or newer." }
Write-Host "Node $(& node --version), npm $(& npm --version)"

# 2. Virtual environment ------------------------------------------------------------------------
Step 'Python virtual environment (.venv)'
$VenvPython = Join-Path $Root '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $VenvPython) {
    $VenvVersion = (& $VenvPython -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>$null)
    if ($LASTEXITCODE -ne 0 -or "$VenvVersion".Trim() -ne $PyVersion) {
        Write-Host 'Existing .venv uses another Python version; recreating it.'
        Remove-Item -LiteralPath (Join-Path $Root '.venv') -Recurse -Force
    }
}
if (-not (Test-Path -LiteralPath $VenvPython)) {
    Invoke-Checked 'python -m venv' { & $PythonExe -m venv .venv }
    Write-Host 'Created .venv'
} else { Write-Host 'Reusing .venv' }

# 3. Requirements -------------------------------------------------------------------------------
Step 'Installing requirements.txt and requirements-api.txt'
$ReqStamp = Join-Path $Root '.venv\.actpath-requirements'
$ReqHash = Get-TextSha256 ((Get-Content -Raw requirements.txt) + (Get-Content -Raw requirements-api.txt))
$ReqCurrent = $false
if ((Test-Path -LiteralPath $ReqStamp) -and ((Get-Content -Raw $ReqStamp).Trim() -eq $ReqHash)) {
    & $VenvPython -c 'import relate, fastapi, uvicorn' *> $null
    $ReqCurrent = ($LASTEXITCODE -eq 0)
}
if ($ReqCurrent) { Write-Host 'Requirements unchanged; skipping pip.' } else {
    Invoke-Checked 'pip install' { & $VenvPython -m pip install --disable-pip-version-check -q -r requirements.txt -r requirements-api.txt }
    Set-Content -LiteralPath $ReqStamp -Value $ReqHash -NoNewline
}
& $VenvPython -c 'from importlib.metadata import version; print("relate-db", version("relate-db"))'

# 4. Verify the Relate store --------------------------------------------------------------------
Step 'Verifying data\ai_act.rl'
if (-not (Test-Path 'data\ai_act.rl') -or -not (Test-Path 'data\ai_act.rl.sha256')) { Fail 'data\ai_act.rl or data\ai_act.rl.sha256 is missing.' }
$ExpectedSha = ((Get-Content -Raw 'data\ai_act.rl.sha256').Trim() -split '\s+')[0].ToLowerInvariant()
$ActualSha = Get-FileSha256 'data\ai_act.rl'
Write-Host "expected $ExpectedSha (data\ai_act.rl.sha256)"
Write-Host "actual   $ActualSha"
if ($ActualSha -ne $ExpectedSha) { Fail 'SHA-256 mismatch: data\ai_act.rl is not the published store. Restore it with: git checkout -- data/ai_act.rl' }
$env:ACTPATH_EXPECTED_STORE_SHA256 = $ExpectedSha
$JudgeOutput = & $VenvPython -m actpath.judge 2>&1
if ($LASTEXITCODE -ne 0) { $JudgeOutput | Write-Host; Fail 'python -m actpath.judge failed; see the output above.' }
$JudgeOutput | Select-Object -First 9 | Write-Host
Write-Host '(full report: python -m actpath.judge)'

# 5. Web dependencies ---------------------------------------------------------------------------
Step 'Installing web dependencies (npm ci in web\)'
$LockStamp = Join-Path $Root 'web\node_modules\.actpath-package-lock'
$LockHash = Get-FileSha256 'web\package-lock.json'
if ((Test-Path -LiteralPath $LockStamp) -and ((Get-Content -Raw $LockStamp).Trim() -eq $LockHash)) {
    Write-Host 'package-lock.json unchanged; skipping npm ci.'
} else {
    Push-Location web
    try { Invoke-Checked 'npm ci' { & npm ci --no-audit --no-fund } } finally { Pop-Location }
    Set-Content -LiteralPath $LockStamp -Value $LockHash -NoNewline
}

# 6. Build the web app against the local API ----------------------------------------------------
# web\next.config.mjs proxies /api/* to ACTPATH_API_ORIGIN; `next build` bakes that rewrite in,
# so the build is redone whenever the API origin or the web\ sources change.
$ApiOrigin = "http://${BindHost}:$ApiPort"
Step "Building the web app (ACTPATH_API_ORIGIN=$ApiOrigin)"
$BuildStamp = Join-Path $Root 'web\.next\actpath-build'
$WebState = "no-git-$([DateTime]::UtcNow.Ticks)"
if (Get-Command git -ErrorAction SilentlyContinue) {
    & git rev-parse --is-inside-work-tree *> $null
    if ($LASTEXITCODE -eq 0) {
        $Tree = (& git rev-parse HEAD:web 2>$null) -join "`n"
        $Diff = (& git diff HEAD -- web 2>$null) -join "`n"
        $Untracked = (& git ls-files -o --exclude-standard -- web 2>$null) -join "`n"
        $WebState = "$Tree`n$(Get-TextSha256 $Diff)`n$(Get-TextSha256 $Untracked)"
    }
}
$BuildKey = Get-TextSha256 "$ApiOrigin`n$WebState"
if ((Test-Path 'web\.next\BUILD_ID') -and (Test-Path -LiteralPath $BuildStamp) -and ((Get-Content -Raw $BuildStamp).Trim() -eq $BuildKey)) {
    Write-Host 'web\ and API origin unchanged; skipping next build.'
} else {
    $env:ACTPATH_API_ORIGIN = $ApiOrigin
    $env:NEXT_TELEMETRY_DISABLED = '1'
    Push-Location web
    try { Invoke-Checked 'npm run build' { & npm run build } } finally { Pop-Location }
    Set-Content -LiteralPath $BuildStamp -Value $BuildKey -NoNewline
}

if ($NoStart) { Step 'Done (-NoStart). Run .\setup.ps1 to start the API and the web app.'; exit 0 }

# 7. Start both servers -------------------------------------------------------------------------
Step 'Starting the API and the web app'
if (-not (Test-PortFree $ApiPort)) { Fail "port $ApiPort is in use; pick another with `$env:API_PORT=..." }
if (-not (Test-PortFree $WebPort)) { Fail "port $WebPort is in use; pick another with `$env:WEB_PORT=..." }

$env:NEXT_TELEMETRY_DISABLED = '1'
$Api = $null
$Web = $null
try {
    $Api = Start-Process -FilePath $VenvPython -ArgumentList @('-m', 'uvicorn', 'api.index:app', '--host', $BindHost, '--port', "$ApiPort") `
        -WorkingDirectory $Root -NoNewWindow -PassThru
    $Web = Start-Process -FilePath 'node' -ArgumentList @('node_modules\next\dist\bin\next', 'start', '-H', $BindHost, '-p', "$WebPort") `
        -WorkingDirectory (Join-Path $Root 'web') -NoNewWindow -PassThru

    $Ready = $false
    for ($i = 0; $i -lt 60 -and -not $Ready; $i++) {
        if ($Api.HasExited -or $Web.HasExited) { Fail 'a server exited during startup; see the log above.' }
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$ApiOrigin/api/health" | Out-Null
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://${BindHost}:$WebPort/" | Out-Null
            $Ready = $true
        } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $Ready) { Fail 'the servers did not answer within 60 seconds.' }

    Write-Host ''
    Write-Host 'ActPath is running (Ctrl-C stops both servers).'
    Write-Host "  API          $ApiOrigin/api/health"
    Write-Host "  Web app      http://${BindHost}:$WebPort/"
    Write-Host "  Judge mode   http://${BindHost}:$WebPort/?mode=judge"

    while (-not $Api.HasExited -and -not $Web.HasExited) { Start-Sleep -Seconds 1 }
    Write-Host 'A server stopped; shutting down the other one.'
} finally {
    # Runs on Ctrl-C too. taskkill /T also stops child processes (uvicorn and next workers).
    foreach ($Proc in @($Api, $Web)) {
        if ($Proc -and -not $Proc.HasExited) { & taskkill /PID $Proc.Id /T /F *> $null }
    }
}
