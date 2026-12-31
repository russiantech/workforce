# setup_venv.ps1 — create venv that works even when Python path has spaces
# Run from project root:  C:\_\workforcev2
#
#   Set-ExecutionPolicy -Scope Process Bypass -Force
#   .\setup_venv.ps1

param(
    [string]$ProjectRoot = (Get-Location).Path,
    [string]$VenvName = "venv"
)

$ErrorActionPreference = "Stop"
Set-Location $ProjectRoot

Write-Host "==> Project: $ProjectRoot"

# Prefer python on PATH
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) {
    Write-Host "python not on PATH. Trying common locations..."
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
if (-not $py) { throw "No Python found. Install Python or add it to PATH." }
Write-Host "==> Base Python: $py"
& $py --version

# If base path has spaces, create a junction (Python 3.10 venv bug on Windows)
$pyDir = Split-Path (Split-Path $py -Parent) -Parent
if ($py -match " ") {
    Write-Host "==> Python path contains spaces — creating C:\Python310 junction if needed"
    if (-not (Test-Path "C:\Python310\python.exe")) {
        $real = Split-Path $py -Parent
        # real install is often ...\Python310
        $installRoot = Split-Path $real -Parent
        if ($installRoot -match "Python3") {
            cmd /c mklink /J C:\Python310 "$installRoot"
        } else {
            cmd /c mklink /J C:\Python310 "$real"
        }
    }
    if (Test-Path "C:\Python310\python.exe") {
        $py = "C:\Python310\python.exe"
        Write-Host "==> Using junction Python: $py"
    }
}

$venvPath = Join-Path $ProjectRoot $VenvName
if (Test-Path $venvPath) {
    Write-Host "==> Removing old $VenvName"
    Remove-Item -Recurse -Force $venvPath
}

Write-Host "==> Creating venv ($VenvName)"
& $py -m pip install --upgrade pip virtualenv
& $py -m virtualenv $venvPath
if (-not (Test-Path (Join-Path $venvPath "Scripts\python.exe"))) {
    throw "venv creation failed"
}

$venvPy = Join-Path $venvPath "Scripts\python.exe"
Write-Host "==> Installing requirements"
& $venvPy -m pip install --upgrade pip
if (Test-Path (Join-Path $ProjectRoot "requirements.txt")) {
    & $venvPy -m pip install -r (Join-Path $ProjectRoot "requirements.txt")
}
& $venvPy -m pip install waitress python-slugify authlib

Write-Host "==> Verifying imports"
& $venvPy -c "import flask, waitress, slugify, authlib; print('imports OK')"

Write-Host ""
Write-Host "Done. Activate with:" -ForegroundColor Green
Write-Host "  .\venv\Scripts\Activate.ps1"
Write-Host "Then test:"
Write-Host "  python app.py"
Write-Host "  python run_production.py"
