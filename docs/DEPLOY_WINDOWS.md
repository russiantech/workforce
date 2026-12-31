# Workforce V2 — Windows 24/7 deployment (NSSM + Waitress)

**Goal:** App reachable on the LAN at `http://SERVER_IP:5000`, starts on every boot, restarts if it crashes.

**Project path used below:** `C:\_\workforcev2`

---

## One-time prerequisites

1. Python 3.10+ installed (if path has spaces, `setup_venv.ps1` handles a junction).
2. MySQL running with the Workforce database.
3. NSSM: https://nssm.cc/download — copy `win64\nssm.exe` to `C:\tools\nssm.exe`.
4. PowerShell **as Administrator** for service + firewall.

---

## Automated install (recommended)

```powershell
cd C:\_\workforcev2
Set-ExecutionPolicy -Scope Process Bypass -Force

# 1) Venv + packages (waitress, slugify, authlib, requirements)
.\setup_venv.ps1

# 2) Smoke-test
.\venv\Scripts\Activate.ps1
python CHECK_STARTUP.py
python run_production.py
# Open http://127.0.0.1:5000 then Ctrl+C

# 3) Windows service — auto start on boot, restart on crash
.\install_service.ps1
```

Service name: **WorkforceV2**

```powershell
sc query WorkforceV2
Get-Content C:\_\workforcev2\logs\app.err.log -Tail 40
```

LAN access: `http://SERVER_LAN_IP:5000`

---

## What the scripts do

| Script | Purpose |
|--------|---------|
| `setup_venv.ps1` | Create `venv` (virtualenv), install requirements + waitress |
| `run_production.py` | Waitress entry: host `0.0.0.0`, port 5000 |
| `install_service.ps1` | NSSM install, auto-start, failure restart, logs, firewall |
| `uninstall_service.ps1` | Remove the service |
| `CHECK_STARTUP.py` | Diagnose import/DB/routes/delete_user |
| `PATCH_DELETE_USER.py` | Apply permanent hard-delete fix in place |

---

## Manual NSSM (if you prefer the GUI)

```powershell
C:\tools\nssm.exe install WorkforceV2
```

| Field | Value |
|-------|--------|
| Path | `C:\_\workforcev2\venv\Scripts\python.exe` |
| Startup directory | `C:\_\workforcev2` |
| Arguments | `run_production.py` |
| I/O Output | `C:\_\workforcev2\logs\app.out.log` |
| I/O Error | `C:\_\workforcev2\logs\app.err.log` |

```powershell
sc config WorkforceV2 start= auto
sc failure WorkforceV2 reset= 0 actions= restart/5000/restart/5000/restart/5000
sc start WorkforceV2
netsh advfirewall firewall add rule name=WorkforceV2 dir=in action=allow protocol=TCP localport=5000
```

Edit existing service:

```powershell
C:\tools\nssm.exe edit WorkforceV2
sc stop WorkforceV2
sc start WorkforceV2
```

---

## Permanent user delete

Hard delete: child rows (`attendance`, notifications, …) are **DELETE**d first, then the user.  
Never `UPDATE ... SET user_id=NULL` (that caused your IntegrityError).

After copying new code:

```powershell
sc stop WorkforceV2
sc start WorkforceV2
```

Or patch only delete:

```powershell
venv\Scripts\python.exe PATCH_DELETE_USER.py
sc stop WorkforceV2
sc start WorkforceV2
```

---

## Troubleshooting

| Symptom | Check |
|---------|--------|
| Service not running | `sc query WorkforceV2`, `logs\app.err.log` |
| Only works on server, not LAN | Firewall port 5000; bind must be `0.0.0.0` |
| ModuleNotFoundError | Activate venv, `pip install -r requirements.txt waitress python-slugify authlib` |
| venv exit 101 | Run `setup_venv.ps1` (junction for paths with spaces) |
| Old Ellipsis delete error | Service still on old code — restart after deploy |

Do **not** run production with `python app.py` + `debug=True` 24/7. Use Waitress + NSSM.
