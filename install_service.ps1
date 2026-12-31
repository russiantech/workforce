# install_service.ps1
# Install Workforce V2 as a Windows service (NSSM + Waitress).
# Run PowerShell AS ADMINISTRATOR from the project root:
#
#   cd C:\_\workforcev2
#   Set-ExecutionPolicy -Scope Process Bypass -Force
#   .\install_service.ps1
#
# Optional parameters:
#   .\install_service.ps1 -ServiceName WorkforceV2 -Port 5000 -NssmPath C:\tools\nssm.exe

param(
    [string]$ProjectRoot = (Get-Location).Path,
    [string]$ServiceName = "WorkforceV2",
    [string]$Port        = "5000",
    [string]$NssmPath    = "C:\tools\nssm.exe",
    [string]$PythonExe   = ""
)

$ErrorActionPreference = "Stop"

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "    OK: $msg" -ForegroundColor Green }
function Write-Warn($msg) { Write-Host "    WARN: $msg" -ForegroundColor Yellow }
function Write-Err($msg)  { Write-Host "    ERROR: $msg" -ForegroundColor Red }

Write-Host "Workforce V2 — Windows service installer" -ForegroundColor White
Write-Host "Project: $ProjectRoot"

# --- Paths ---
if (-not $PythonExe) {
    $candidates = @(
        (Join-Path $ProjectRoot "venv\Scripts\python.exe"),
        (Join-Path $ProjectRoot "env\Scripts\python.exe")
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $PythonExe = $c; break }
    }
}
if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
    Write-Err "venv python not found. Create venv first, then re-run."
    Write-Host "  Example:  python -m virtualenv venv"
    Write-Host "            .\venv\Scripts\Activate.ps1"
    Write-Host "            python -m pip install -r requirements.txt waitress"
    exit 1
}
Write-Ok "Python: $PythonExe"

$RunScript = Join-Path $ProjectRoot "run_production.py"
if (-not (Test-Path $RunScript)) {
    Write-Step "Creating run_production.py"
    @"
from waitress import serve
from web import create_app

app = create_app()

if __name__ == "__main__":
    serve(app, host="0.0.0.0", port=$Port, threads=8, channel_timeout=120, ident="WorkforceV2")
"@ | Set-Content -Encoding UTF8 $RunScript
    Write-Ok "Wrote $RunScript"
}

# Ensure waitress installed
Write-Step "Checking waitress"
& $PythonExe -c "import waitress" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "    Installing waitress..."
    & $PythonExe -m pip install waitress
}
Write-Ok "waitress available"

# Logs folder
$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Write-Ok "Logs: $LogDir"

# NSSM
Write-Step "NSSM"
if (-not (Test-Path $NssmPath)) {
    Write-Warn "nssm.exe not found at $NssmPath"
    Write-Host "    Download: https://nssm.cc/download  (use win64\nssm.exe)"
    Write-Host "    Place it at C:\tools\nssm.exe  (or pass -NssmPath)"
    # Try PATH
    $fromPath = Get-Command nssm -ErrorAction SilentlyContinue
    if ($fromPath) {
        $NssmPath = $fromPath.Source
        Write-Ok "Found nssm on PATH: $NssmPath"
    } else {
        Write-Err "Install NSSM and re-run."
        exit 1
    }
} else {
    Write-Ok "NSSM: $NssmPath"
}

# Stop/remove existing service if present
Write-Step "Service: $ServiceName"
$existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "    Existing service found — stopping and removing..."
    & $NssmPath stop $ServiceName confirm 2>$null
    Start-Sleep -Seconds 2
    & $NssmPath remove $ServiceName confirm 2>$null
    Start-Sleep -Seconds 1
    Write-Ok "Old service removed"
}

# Install
Write-Step "Installing service"
& $NssmPath install $ServiceName $PythonExe $RunScript
if ($LASTEXITCODE -ne 0) { Write-Err "nssm install failed"; exit 1 }

& $NssmPath set $ServiceName AppDirectory $ProjectRoot
& $NssmPath set $ServiceName DisplayName "Workforce V2 App"
& $NssmPath set $ServiceName Description "Workforce Flask app (Waitress) — LAN 24/7"
& $NssmPath set $ServiceName Start SERVICE_AUTO_START
& $NssmPath set $ServiceName AppStdout (Join-Path $LogDir "app.out.log")
& $NssmPath set $ServiceName AppStderr (Join-Path $LogDir "app.err.log")
& $NssmPath set $ServiceName AppRotateFiles 1
& $NssmPath set $ServiceName AppRotateBytes 2097152
& $NssmPath set $ServiceName AppEnvironmentExtra "FLASK_APP=app.py"

# Recovery: restart after 5s on failure
sc.exe failure $ServiceName reset= 0 actions= restart/5000/restart/5000/restart/5000 | Out-Null
sc.exe config $ServiceName start= auto | Out-Null

Write-Step "Starting service"
& $NssmPath start $ServiceName
Start-Sleep -Seconds 3

$status = (Get-Service -Name $ServiceName -ErrorAction SilentlyContinue).Status
if ($status -eq "Running") {
    Write-Ok "Service is RUNNING"
} else {
    Write-Warn "Service status: $status — check $LogDir\app.err.log"
}

# Firewall
Write-Step "Firewall (port $Port)"
try {
    $ruleName = "WorkforceV2-TCP-$Port"
    $rule = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    if (-not $rule) {
        New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null
        Write-Ok "Inbound rule created for TCP $Port"
    } else {
        Write-Ok "Firewall rule already exists"
    }
} catch {
    Write-Warn "Could not set firewall rule (run as Admin): $_"
    Write-Host "    Manual:  netsh advfirewall firewall add rule name=WorkforceV2 dir=in action=allow protocol=TCP localport=$Port"
}

# LAN tip
Write-Step "Access"
$ip = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.PrefixOrigin -ne "WellKnown" } | Select-Object -First 1).IPAddress
Write-Host "    Local:   http://127.0.0.1:$Port"
if ($ip) { Write-Host "    Network: http://${ip}:$Port" -ForegroundColor Green }

Write-Host "`nDone. Manage with:" -ForegroundColor White
Write-Host "  sc stop $ServiceName"
Write-Host "  sc start $ServiceName"
Write-Host "  sc query $ServiceName"
Write-Host "  $NssmPath edit $ServiceName"
Write-Host "  Get-Content $LogDir\app.err.log -Tail 50"
