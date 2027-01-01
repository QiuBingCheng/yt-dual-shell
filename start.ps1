# One-command local start (Windows). Press Ctrl+C to stop both servers.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'

function Assert-LastExit($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed (exit code $LASTEXITCODE)" }
}

# All Python packages go into backend\.venv, never into the global interpreter
if (-not (Test-Path $python)) {
    python -m venv (Join-Path $root 'backend\.venv')
    Assert-LastExit 'Creating virtual environment'
}
& $python -m pip install -q --disable-pip-version-check -r (Join-Path $root 'backend\requirements.txt')
Assert-LastExit 'pip install'

if (-not (Test-Path (Join-Path $root 'frontend\node_modules'))) {
    npm --prefix (Join-Path $root 'frontend') ci
    Assert-LastExit 'npm ci'
}

$backend = Start-Process -FilePath $python -PassThru -NoNewWindow `
    -WorkingDirectory (Join-Path $root 'backend') `
    -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', '8000'
try {
    Write-Host 'Open http://localhost:5173'
    npm --prefix (Join-Path $root 'frontend') run dev
}
finally {
    # The venv launcher spawns a child process, so stop the whole tree
    if (-not $backend.HasExited) { taskkill /PID $backend.Id /T /F | Out-Null }
}
