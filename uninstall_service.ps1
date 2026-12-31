# uninstall_service.ps1 — remove Workforce Windows service
# Run as Administrator:
#   .\uninstall_service.ps1

param(
    [string]$ServiceName = "WorkforceV2",
    [string]$NssmPath = "C:\tools\nssm.exe"
)

if (-not (Test-Path $NssmPath)) {
    $fromPath = Get-Command nssm -ErrorAction SilentlyContinue
    if ($fromPath) { $NssmPath = $fromPath.Source }
}

Write-Host "Stopping and removing $ServiceName ..."
& $NssmPath stop $ServiceName confirm 2>$null
Start-Sleep -Seconds 2
& $NssmPath remove $ServiceName confirm 2>$null
Write-Host "Done."
