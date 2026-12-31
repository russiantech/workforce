# install_service.ps1 - Install Workforce as Windows service (NSSM + Waitress)
# Run PowerShell AS ADMINISTRATOR from project root:
#   Set-ExecutionPolicy -Scope Process Bypass -Force
#   .\install_service.ps1
#
# Optional:
#   .\install_service.ps1 -ServiceName WorkforceV2 -Port 8000 -NssmPath C:\tools\nssm.exe

param(
    [string]$ProjectRoot = (Get-Location).Path,
    [string]$ServiceName = "WorkforceV2",
    [int]$Port = 8000,
    [string]$NssmPath = "C:\tools\nssm.exe",
    [string]$PythonExe = ""
)

$ErrorActionPreference = "Stop"

function Write-Step([string]$msg) { Write-Host ""; Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Ok([string]$msg)   { Write-Host "    OK: $msg" -ForegroundColor Green }
function Write-Warn([string]$msg) { Write-Host "    WARN: $msg" -ForegroundColor Yellow }
function Write-Err([string]$msg)  { Write-Host "    ERROR: $msg" -ForegroundColor Red }

Write-Host "Workforce V2 - Windows service installer"
Write-Host "Project: $ProjectRoot"
Write-Host "Port: $Port"

if (-not $PythonExe) {
    $c1 = Join-Path $ProjectRoot "venv\Scripts\python.exe"
    $c2 = Join-Path $ProjectRoot "env\Scripts\python.exe"
    if (Test-Path $c1) { $PythonExe = $c1 }
    elseif (Test-Path $c2) { $PythonExe = $c2 }
}
if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
    Write-Err "venv python not found. Run setup_venv.ps1 first."
    exit 1
}
Write-Ok "Python: $PythonExe"

$RunScript = Join-Path $ProjectRoot "run_production.py"
# Write run_production.py without breaking PowerShell parsing
$lines = @(
    'from waitress import serve',
    'from web import create_app',
    '',
    'app = create_app()',
    '',
    'if __name__ == "__main__":',
    "    serve(app, host=`"0.0.0.0`", port=$Port, threads=8, channel_timeout=120, ident=`"WorkforceV2`")"
)
$lines | Set-Content -Path $RunScript -Encoding UTF8
Write-Ok "Wrote run_production.py (port $Port)"

Write-Step "Checking waitress"
& $PythonExe -c "import waitress" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $PythonExe -m pip install waitress
}
Write-Ok "waitress ready"

$LogDir = Join-Path $ProjectRoot "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
Write-Ok "Logs: $LogDir"

Write-Step "NSSM"
if (-not (Test-Path $NssmPath)) {
    $fromPath = Get-Command nssm -ErrorAction SilentlyContinue
    if ($fromPath) { $NssmPath = $fromPath.Source }
    else {
        Write-Err "nssm.exe not found at $NssmPath"
        Write-Host "Download https://nssm.cc/download and put win64\nssm.exe at C:\tools\nssm.exe"
        exit 1
    }
}
Write-Ok "NSSM: $NssmPath"

Write-Step "Service $ServiceName"
$existing = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($existing) {
    & $NssmPath stop $ServiceName confirm 2>$null
    Start-Sleep -Seconds 2
    & $NssmPath remove $ServiceName confirm 2>$null
    Start-Sleep -Seconds 1
    Write-Ok "Removed old service"
}

Write-Step "Installing"
& $NssmPath install $ServiceName $PythonExe $RunScript
if ($LASTEXITCODE -ne 0) { Write-Err "nssm install failed"; exit 1 }

& $NssmPath set $ServiceName AppDirectory $ProjectRoot
& $NssmPath set $ServiceName DisplayName "Workforce V2 App"
& $NssmPath set $ServiceName Description "Workforce Flask app (Waitress) LAN 24/7"
& $NssmPath set $ServiceName Start SERVICE_AUTO_START
& $NssmPath set $ServiceName AppStdout (Join-Path $LogDir "app.out.log")
& $NssmPath set $ServiceName AppStderr (Join-Path $LogDir "app.err.log")
& $NssmPath set $ServiceName AppRotateFiles 1
& $NssmPath set $ServiceName AppRotateBytes 2097152
& $NssmPath set $ServiceName AppEnvironmentExtra "FLASK_APP=app.py"

sc.exe failure $ServiceName reset= 0 actions= restart/5000/restart/5000/restart/5000 | Out-Null
sc.exe config $ServiceName start= auto | Out-Null

Write-Step "Starting"
& $NssmPath start $ServiceName
Start-Sleep -Seconds 3

$svc = Get-Service -Name $ServiceName -ErrorAction SilentlyContinue
if ($svc -and $svc.Status -eq "Running") {
    Write-Ok "Service is RUNNING"
} else {
    Write-Warn "Status: $($svc.Status) - check logs\app.err.log"
}

Write-Step "Firewall TCP $Port"
try {
    $ruleName = "WorkforceV2-TCP-$Port"
    if (-not (Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null
        Write-Ok "Firewall rule created"
    } else {
        Write-Ok "Firewall rule already exists"
    }
} catch {
    Write-Warn "Firewall rule failed (need Admin)"
    Write-Host "  netsh advfirewall firewall add rule name=WorkforceV2 dir=in action=allow protocol=TCP localport=$Port"
}

Write-Step "Access"
Write-Host "  Local:   http://127.0.0.1:$Port"
try {
    $ip = (Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.IPAddress -notlike "127.*" -and $_.PrefixOrigin -ne "WellKnown" } |
        Select-Object -First 1).IPAddress
    if ($ip) { Write-Host "  Network: http://${ip}:$Port" -ForegroundColor Green }
} catch {}

Write-Host ""
Write-Host "Manage:  sc stop $ServiceName"
Write-Host "         sc start $ServiceName"
Write-Host "         sc query $ServiceName"
Write-Host "Edit:    $NssmPath edit $ServiceName"
Write-Host "Logs:    Get-Content $LogDir\app.err.log -Tail 50"
