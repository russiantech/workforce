# setup_venv.ps1 - create venv and install dependencies
#   Set-ExecutionPolicy -Scope Process Bypass -Force
#   .\setup_venv.ps1

param(
    [string]$ProjectRoot = (Get-Location).Path,
    [string]$VenvName = "venv"
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

Write-Host "==> Project: $ProjectRoot"

$py = $null
$cmd = Get-Command python -ErrorAction SilentlyContinue
if ($cmd) { $py = $cmd.Source }

if (-not $py) {
    Write-Host "==> python not on PATH, searching..."
    $candidates = @(
        "C:\Python310\python.exe",
        "C:\Python311\python.exe",
        "C:\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $py = $c; break }
    }
}

if (-not $py) {
    throw "No Python found. Install Python 3.10+ or add it to PATH."
}

Write-Host "==> Base Python: $py"
& $py --version

if ($py -match " ") {
    Write-Host "==> Path has spaces; ensuring C:\Python310 junction"
    if (-not (Test-Path "C:\Python310\python.exe")) {
        $real = Split-Path $py -Parent
        $installRoot = Split-Path $real -Parent
        if ($installRoot -match "Python3") {
            cmd /c mklink /J C:\Python310 "$installRoot"
        } else {
            cmd /c mklink /J C:\Python310 "$real"
        }
    }
    if (Test-Path "C:\Python310\python.exe") {
        $py = "C:\Python310\python.exe"
        Write-Host "==> Using junction: $py"
    }
}

$venvPath = Join-Path $ProjectRoot $VenvName
if (Test-Path $venvPath) {
    Write-Host "==> Removing old $VenvName"
    Remove-Item -Recurse -Force $venvPath
}

Write-Host "==> Creating venv"
& $py -m pip install --upgrade pip virtualenv
& $py -m virtualenv $venvPath

$venvPy = Join-Path $venvPath "Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    throw "venv creation failed"
}

Write-Host "==> Installing requirements"
& $venvPy -m pip install --upgrade pip
$req = Join-Path $ProjectRoot "requirements.txt"
if (Test-Path $req) {
    & $venvPy -m pip install -r $req
}
& $venvPy -m pip install waitress python-slugify authlib

Write-Host "==> Verifying imports"
& $venvPy -c "import flask, waitress, slugify, authlib; print('imports OK')"

Write-Host ""
Write-Host "Done. Activate with:" -ForegroundColor Green
Write-Host "  .\venv\Scripts\Activate.ps1"
Write-Host "Then test:"
Write-Host "  python run_production.py"
Write-Host "  (listens on http://0.0.0.0:8000)"
