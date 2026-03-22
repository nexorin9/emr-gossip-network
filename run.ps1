#!/usr/bin/env pwsh
# run.ps1 - Run EMR Gossip Network CLI
# Usage: .\run.ps1 [arguments]

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Arguments
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$CliDist = Join-Path $ProjectRoot "cli\dist\index.js"

# Check if CLI is built
if (-not (Test-Path $CliDist)) {
    Write-Host "CLI not built yet. Building now..." -ForegroundColor Yellow
    & (Join-Path $ProjectRoot "build_cli.ps1")
}

# Check Python environment
Write-Host "[ENV] Checking Python..." -ForegroundColor Gray
try {
    $pythonVersion = python --version 2>&1
    Write-Host "  $pythonVersion" -ForegroundColor Gray
} catch {
    Write-Host "  ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "  Please install Python 3.8+ and run: pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

# Check if Python dependencies are installed
Write-Host "[ENV] Checking Python dependencies..." -ForegroundColor Gray
try {
    python -c "import networkx, pandas, rich" 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        throw "Missing dependencies"
    }
    Write-Host "  All dependencies installed" -ForegroundColor Gray
} catch {
    Write-Host "  WARNING: Some Python dependencies may be missing" -ForegroundColor Yellow
    Write-Host "  Run: pip install -r requirements.txt" -ForegroundColor Gray
}

# Run CLI with arguments
Write-Host "" -ForegroundColor Gray
if ($Arguments.Count -eq 0) {
    # No arguments, show help
    node $CliDist --help
} else {
    node $CliDist $Arguments
}