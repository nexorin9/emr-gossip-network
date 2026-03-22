#!/usr/bin/env pwsh
# build_cli.ps1 - Build TypeScript CLI for EMR Gossip Network
# Usage: .\build_cli.ps1

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$CliDir = Join-Path $ProjectRoot "cli"
$DistDir = Join-Path $CliDir "dist"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "EMR Gossip Network - CLI Build Script" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# Check Node.js installation
Write-Host "`n[1/4] Checking Node.js..." -ForegroundColor Yellow
try {
    $nodeVersion = node --version
    Write-Host "  Node.js version: $nodeVersion" -ForegroundColor Green
} catch {
    Write-Host "  ERROR: Node.js is not installed or not in PATH" -ForegroundColor Red
    exit 1
}

# Check npm installation
Write-Host "[2/4] Checking npm..." -ForegroundColor Yellow
try {
    $npmVersion = npm --version
    Write-Host "  npm version: $npmVersion" -ForegroundColor Green
} catch {
    Write-Host "  ERROR: npm is not installed or not in PATH" -ForegroundColor Red
    exit 1
}

# Install CLI dependencies if node_modules doesn't exist
Write-Host "[3/4] Installing CLI dependencies..." -ForegroundColor Yellow
Push-Location $CliDir
try {
    if (-not (Test-Path "node_modules")) {
        Write-Host "  Running npm install..." -ForegroundColor Gray
        npm install
        if ($LASTEXITCODE -ne 0) {
            throw "npm install failed"
        }
        Write-Host "  Dependencies installed successfully" -ForegroundColor Green
    } else {
        Write-Host "  node_modules already exists, skipping install" -ForegroundColor Gray
    }

    # Build TypeScript
    Write-Host "`n[4/4] Building TypeScript..." -ForegroundColor Yellow
    npm run build
    if ($LASTEXITCODE -ne 0) {
        throw "npm run build failed"
    }

    # Verify dist output
    if (Test-Path (Join-Path $DistDir "index.js")) {
        $fileInfo = Get-Item (Join-Path $DistDir "index.js")
        Write-Host "  Build successful!" -ForegroundColor Green
        Write-Host "  Output: $($fileInfo.FullName)" -ForegroundColor Gray
        Write-Host "  Size: $([math]::Round($fileInfo.Length / 1KB, 2)) KB" -ForegroundColor Gray
    } else {
        throw "Build output not found at $DistDir/index.js"
    }
} finally {
    Pop-Location
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "Build completed successfully!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`nNext steps:" -ForegroundColor Yellow
Write-Host "  1. Run CLI: node cli/dist/index.js --help" -ForegroundColor White
Write-Host "  2. Or use run.ps1: .\run.ps1 --help" -ForegroundColor White