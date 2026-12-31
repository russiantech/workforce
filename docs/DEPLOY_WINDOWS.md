# Deploy & recover on Windows server (`C:\_\workforcev2`)

## Why you still see the old error

The log line:

```text
ERROR in routes [...\auth\routes.py:448]: Ellipsis
```

comes from **old code**:

```python
current_app.logger.exception(...)   # literally Ellipsis
```

The fixed file logs a real message and **never** hard-deletes the user.  
If you still see `Ellipsis`, the server is **not running the updated `routes.py`**.

Typical causes:

- Files copied to the wrong folder  
- App service not restarted (old process still in memory)  
- Multiple copies of the project; service points at another path  

---

## Fix delete in 2 minutes (without full redeploy)

1. Copy `PATCH_DELETE_USER.py` into `C:\_\workforcev2\`.
2. Open **cmd** or PowerShell:

```bat
cd C:\_\workforcev2
venv\Scripts\python.exe PATCH_DELETE_USER.py
```

3. **Fully restart** the app:
   - Stop the Windows service / NSSM / Task Scheduler job / IIS site  
   - Start it again  
   - Or kill the old `python.exe` running Workforce, then start fresh  

4. Confirm on disk:

```bat
findstr /n "UPDATE user SET deleted" web\auth\routes.py
findstr /n "exception(...)" web\auth\routes.py
```

- First command should find a match.  
- Second should find **nothing** inside `delete_user`.

---

## App “not opening” on the LAN

Run diagnostics:

```bat
cd C:\_\workforcev2
venv\Scripts\python.exe CHECK_STARTUP.py
```

This reports:

- Import / `create_app` failures  
- Whether `/performance` is registered  
- Database connectivity  
- Whether `delete_user` is the safe version  

Then try a **foreground** start so errors are visible:

```bat
cd C:\_\workforcev2
venv\Scripts\python.exe app.py
```

Leave that window open and browse to `http://SERVER_IP:PORT` from another PC.

### Common reasons the site is unreachable

| Issue | What to do |
|--------|------------|
| Process crashed on import | Fix the traceback from `CHECK_STARTUP.py` / console |
| Listening only on `127.0.0.1` | Bind to `0.0.0.0` so LAN clients can connect |
| Windows Firewall | Allow inbound TCP on the app port |
| Wrong port | Match the URL to the port in `app.py` / service config |
| DB down | Fix MySQL service / URI in `web/confiq.py` or `.env` |
| Old process holding the port | End the old `python.exe` in Task Manager |

### Bind to all interfaces (example)

If `app.py` ends with something like:

```python
app.run(debug=False)
```

use:

```python
app.run(host="0.0.0.0", port=5000, debug=False)
```

(or the port your service already uses).

---

## Full update from the zip

1. Stop the app service.  
2. Backup `C:\_\workforcev2`.  
3. Overwrite with the new tree (keep your `web/.env` / `confiq.py` secrets).  
4. Ensure these exist:

   - `web\views\performance.py`  
   - `web\templates\performance\index.html`  
   - `web\auth\routes.py` (with `UPDATE user SET deleted`)  
   - `web\__init__.py` (registers `performance_views`)  

5. `venv\Scripts\python.exe CHECK_STARTUP.py`  
6. Start the service; test from another PC on the LAN.

---

## After fix — expected behaviour

- Deactivate user → success JSON, **no** IntegrityError  
- `errors.log` does **not** show `Ellipsis`  
- `/performance` loads for admin/hr/md/manager/dev  
- App listens and answers on the LAN IP
