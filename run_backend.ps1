# Standalone PowerShell launcher for the FastAPI backend.
# Right-click and choose "Run with PowerShell", or run from a terminal.

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendPath = Join-Path $ProjectRoot "driverbackend"
$VenvPython = Join-Path $BackendPath "venv\Scripts\python.exe"
$VenvActivate = Join-Path $BackendPath "venv\Scripts\Activate.ps1"

function Write-Status([string]$Message) {
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-Failure([string]$Message) {
    Write-Host "[ERROR] $Message" -ForegroundColor Red
}

try {
    if (-not (Test-Path -LiteralPath $BackendPath)) {
        throw "Backend folder was not found: $BackendPath"
    }
    if (-not (Test-Path -LiteralPath $VenvPython)) {
        throw "Virtual environment Python was not found: $VenvPython"
    }
    if (-not (Test-Path -LiteralPath $VenvActivate)) {
        throw "Virtual environment activation script was not found: $VenvActivate"
    }

    Write-Status "Starting Driver Drowsiness FastAPI backend"
    Write-Host "Backend:  http://127.0.0.1:8000" -ForegroundColor Cyan
    Write-Host "API docs: http://localhost:8000/docs" -ForegroundColor Cyan
    Write-Host "Auto-reload is enabled. Press Ctrl+C to stop the server." -ForegroundColor Yellow

    Push-Location $BackendPath
    try {
        & $VenvActivate
        & $VenvPython -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload --reload-dir $BackendPath
        if ($LASTEXITCODE -ne 0) {
            throw "Uvicorn exited with code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }
}
catch {
    Write-Failure $_.Exception.Message
    Write-Host "Check that requirements are installed in driverbackend\venv." -ForegroundColor Yellow
    Read-Host "Press Enter to close"
    exit 1
}
